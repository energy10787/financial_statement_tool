"""Turns an uploaded PDF into an account, a statement and its transactions."""

import hashlib
import logging
from dataclasses import asdict
from pathlib import Path

from sqlmodel import Session, delete, select

from app.models import Account, Holding, Performance, Statement, StatementStatus, Trade, Transaction
from app.parsers.base import ParsedStatement, ParseError
from app.parsers.registry import find_parser
from app.services.card_payments import label_card_payments
from app.services.categorize import categorize
from app.services.chosen_categories import apply_chosen_categories
from app.services.pdf import read_document

logger = logging.getLogger(__name__)

RESULT_TABLES = (Transaction, Holding, Trade, Performance)  # what reading a statement produces


class DuplicateStatement(Exception):
    def __init__(self, existing: Statement):
        super().__init__(f"This file was already uploaded as {existing.filename}.")


def pdf_path(uploads_dir: Path, statement: Statement) -> Path:
    return uploads_dir / f"{statement.sha256}.pdf"


def ingest(session: Session, uploads_dir: Path, filename: str, content: bytes) -> Statement:
    """Keep the PDF and parse it.

    The PDF is kept even if parsing fails, so it can be retried after a parser is added.
    """
    sha256 = hashlib.sha256(content).hexdigest()
    existing = session.exec(select(Statement).where(Statement.sha256 == sha256)).first()
    if existing:
        raise DuplicateStatement(existing)

    statement = Statement(filename=filename, sha256=sha256, status=StatementStatus.FAILED)
    pdf_path(uploads_dir, statement).write_bytes(content)
    session.add(statement)
    session.flush()
    return parse_statement(session, uploads_dir, statement)


def parse_statement(session: Session, uploads_dir: Path, statement: Statement) -> Statement:
    """Parse the stored PDF, replacing the results of any earlier attempt."""
    try:
        document = read_document(pdf_path(uploads_dir, statement).read_bytes())
        parser = find_parser(document)
        parsed = parser.parse(document) if parser else []
    except ParseError as error:
        _clear_results(session, statement, StatementStatus.FAILED, str(error))
    except Exception:  # a bug in one parser must not lose the upload
        logger.exception("Could not parse statement %s", statement.id)
        _clear_results(
            session, statement, StatementStatus.FAILED,
            "The parser hit an unexpected error. See the backend log.",
        )
    else:
        if not parsed:
            _clear_results(
                session, statement, StatementStatus.UNSUPPORTED,
                "This does not look like a bank or credit card statement.",
            )
        else:
            _store_results(session, statement, parsed)
            session.flush()
            if copied := _find_copied(session, statement):
                _clear_results(
                    session, statement, StatementStatus.NEEDS_REVIEW,
                    f"This is another copy of {copied.filename}, so it was not counted again. "
                    "You can delete it.",
                )
            label_card_payments(session)
            apply_chosen_categories(session)
    _delete_unused_accounts(session)
    session.commit()
    session.refresh(statement)
    return statement


def delete_statement(session: Session, uploads_dir: Path, statement: Statement) -> None:
    path = pdf_path(uploads_dir, statement)
    _delete_results(session, statement)
    session.delete(statement)
    _delete_unused_accounts(session)
    session.commit()
    path.unlink(missing_ok=True)


def delete_all_statements(session: Session, uploads_dir: Path) -> None:
    """Delete every statement. Categories chosen for merchants are kept for new ones."""
    paths = [pdf_path(uploads_dir, item) for item in session.exec(select(Statement))]
    for table in (*RESULT_TABLES, Statement, Account):
        session.exec(delete(table))
    session.commit()
    for path in paths:
        path.unlink(missing_ok=True)


def _delete_unused_accounts(session: Session) -> None:
    """Remove accounts that no statement belongs to, so they leave the account filter."""
    session.flush()
    on_statements = select(Statement.account_id).where(Statement.account_id.is_not(None))
    in_results = [Account.id.not_in(select(table.account_id)) for table in RESULT_TABLES]
    session.exec(delete(Account).where(Account.id.not_in(on_statements), *in_results))


def _delete_results(session: Session, statement: Statement) -> None:
    for table in RESULT_TABLES:
        session.exec(delete(table).where(table.statement_id == statement.id))


def _clear_results(
    session: Session, statement: Statement, status: StatementStatus, message: str | None
) -> None:
    _delete_results(session, statement)
    statement.status = status
    statement.message = message
    statement.account_id = None
    statement.period_start = None
    statement.period_end = None


def _store_results(
    session: Session, statement: Statement, parsed: list[ParsedStatement]
) -> None:
    """Store one parsed statement for each account in the PDF."""
    problems = list(dict.fromkeys(problem for item in parsed for problem in _find_problems(item)))
    notes = list(dict.fromkeys(note for item in parsed for note in item.notes))
    status = StatementStatus.NEEDS_REVIEW if problems else StatementStatus.PARSED
    _clear_results(session, statement, status, " ".join(problems or notes) or None)
    statement.period_start = min(item.period_start for item in parsed)
    statement.period_end = max(item.period_end for item in parsed)
    for item in parsed:
        account = _get_or_create_account(session, item)
        statement.account_id = statement.account_id or account.id
        session.add_all(
            Transaction(
                statement_id=statement.id,
                account_id=account.id,
                date=transaction.date,
                description=transaction.description,
                amount_cents=transaction.amount_cents,
                category=transaction.category or categorize(transaction.description, transaction.amount_cents),
            )
            for transaction in item.transactions
        )
        ids = {"statement_id": statement.id, "account_id": account.id}
        session.add_all(
            Holding(**ids, as_of=item.period_end, **asdict(holding)) for holding in item.holdings
        )
        session.add_all(Trade(**ids, **asdict(trade)) for trade in item.trades)
        session.add_all(Performance(**ids, **asdict(period)) for period in item.performance)


def _find_copied(session: Session, statement: Statement) -> Statement | None:
    """Find a statement with the same contents.

    Banks can create a new file for each download, so copies can differ in their bytes.
    """
    same_period = select(Statement).where(
        Statement.id != statement.id,
        Statement.account_id == statement.account_id,
        Statement.period_start == statement.period_start,
        Statement.period_end == statement.period_end,
    )
    contents = _contents(session, statement)
    return next(
        (other for other in session.exec(same_period) if _contents(session, other) == contents),
        None,
    )


def _contents(session: Session, statement: Statement) -> list[list[tuple]]:
    # Categories are left out, because the user can change them.
    columns = [
        (Transaction.account_id, Transaction.date, Transaction.description, Transaction.amount_cents),
        (Holding.account_id, Holding.name, Holding.quantity, Holding.value_cents),
        (Trade.account_id, Trade.date, Trade.name, Trade.quantity, Trade.amount_cents),
        (Performance.account_id, Performance.start, Performance.end, Performance.gain_cents),
    ]
    return [
        sorted(
            tuple(row)
            for row in session.exec(select(*names).where(table.statement_id == statement.id))
        )
        for table, names in zip(RESULT_TABLES, columns, strict=True)
    ]


def _find_problems(parsed: ParsedStatement) -> list[str]:
    problems = list(parsed.warnings)
    if parsed.balance_difference_cents:
        problems.append(
            f"The transactions are off from the statement's balances by "
            f"${abs(parsed.balance_difference_cents) / 100:,.2f}."
        )
    return problems


def _get_or_create_account(session: Session, parsed: ParsedStatement) -> Account:
    account = session.exec(
        select(Account).where(
            Account.institution == parsed.institution,
            Account.account_type == parsed.account_type,
            Account.last4 == parsed.account_last4,
        )
    ).first()
    if account is None:
        account = Account(
            institution=parsed.institution,
            account_type=parsed.account_type,
            last4=parsed.account_last4,
        )
        session.add(account)
        session.flush()
    return account
