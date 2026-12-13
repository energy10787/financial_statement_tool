"""Turns an uploaded PDF into an account, a statement and its transactions."""

import hashlib
import logging
from pathlib import Path

from sqlmodel import Session, delete, select

from app.models import Account, Statement, StatementStatus, Transaction
from app.parsers.base import ParsedStatement, ParseError
from app.parsers.registry import find_parser
from app.services.categorize import categorize
from app.services.pdf import read_document

logger = logging.getLogger(__name__)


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
        parsed = parser.parse(document) if parser else None
    except ParseError as error:
        _clear_results(session, statement, StatementStatus.FAILED, str(error))
    except Exception:  # a bug in one parser must not lose the upload
        logger.exception("Could not parse statement %s", statement.id)
        _clear_results(
            session, statement, StatementStatus.FAILED,
            "The parser hit an unexpected error. See the backend log.",
        )
    else:
        if parsed is None:
            _clear_results(
                session, statement, StatementStatus.UNSUPPORTED,
                "This does not look like a bank or credit card statement.",
            )
        else:
            _store_results(session, statement, parsed)
    _delete_unused_accounts(session)
    session.commit()
    session.refresh(statement)
    return statement


def delete_statement(session: Session, uploads_dir: Path, statement: Statement) -> None:
    path = pdf_path(uploads_dir, statement)
    session.exec(delete(Transaction).where(Transaction.statement_id == statement.id))
    session.delete(statement)
    _delete_unused_accounts(session)
    session.commit()
    path.unlink(missing_ok=True)


def _delete_unused_accounts(session: Session) -> None:
    """Remove accounts that no statement belongs to, so they leave the account filter."""
    session.flush()
    used = select(Statement.account_id).where(Statement.account_id.is_not(None))
    session.exec(delete(Account).where(Account.id.not_in(used)))


def _clear_results(
    session: Session, statement: Statement, status: StatementStatus, message: str | None
) -> None:
    session.exec(delete(Transaction).where(Transaction.statement_id == statement.id))
    statement.status = status
    statement.message = message
    statement.account_id = None
    statement.period_start = None
    statement.period_end = None


def _store_results(session: Session, statement: Statement, parsed: ParsedStatement) -> None:
    problem = _find_problem(parsed)
    status = StatementStatus.NEEDS_REVIEW if problem else StatementStatus.PARSED
    _clear_results(session, statement, status, problem)
    account = _get_or_create_account(session, parsed)
    statement.account_id = account.id
    statement.period_start = parsed.period_start
    statement.period_end = parsed.period_end
    session.add_all(
        Transaction(
            statement_id=statement.id,
            account_id=account.id,
            date=item.date,
            description=item.description,
            amount_cents=item.amount_cents,
            category=categorize(item.description),
        )
        for item in parsed.transactions
    )


def _find_problem(parsed: ParsedStatement) -> str | None:
    problems = list(parsed.warnings)
    if parsed.balance_difference_cents:
        problems.append(
            f"The transactions are off from the statement's balances by "
            f"${abs(parsed.balance_difference_cents) / 100:,.2f}."
        )
    elif parsed.balance_difference_cents is None and not parsed.transactions:
        problems.append("No transactions were found.")
    return " ".join(problems) or None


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
