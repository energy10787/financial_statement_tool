"""Fidelity investment reports: brokerage, cash management, HSA and retirement accounts.

One PDF can cover several accounts. The header of each page names the account it is about.
"""

import re
from dataclasses import dataclass, field, replace
from datetime import date

from app.models import AccountType, AssetKind
from app.parsers.base import (
    ParsedHolding,
    ParsedPerformance,
    ParsedStatement,
    ParsedTrade,
    ParsedTransaction,
    ParseError,
    StatementDocument,
    StatementParser,
    to_cents,
)
from app.parsers.general.rows import Vocabulary, read_rows
from app.parsers.investments import UNBALANCED, is_balanced, read_values, to_number, without_reinvested
from app.parsers.text import Amount, Line, find_amounts, find_period, is_date_range, leading_date
from app.services.categorize import TRANSFER

_ACCOUNT_HEADER = re.compile(r"^Account\s*(?:#|Number:)\s*\S*(\d{4})$", re.IGNORECASE)
_YEAR_END_TITLE = re.compile(r"\d{4} YEAR-END INVESTMENT REPORT", re.IGNORECASE)
_SECURITY = re.compile(r"(?P<name>.+?) (?=\S*\d)[0-9A-Z]{9} (?P<kind>[A-Za-z][A-Za-z ]+)")

_MONEY = r"-?\$?[\d,]*\.\d{2}"
# Description, market value at the start (not in year-end reports), quantity, price, market
# value, and cost. A letter after the cost refers to a footnote.
_HOLDING = re.compile(
    rf"(?P<name>.+?)\s+(?:(?:-|unavailable|{_MONEY})\s+)?(?P<quantity>-?[\d,]*\.\d{{3}})"
    rf"\s+\$?(?P<price>[\d,]*\.\d{{4}})\s+(?P<value>{_MONEY})(?:\s+(?P<cost>{_MONEY})(?!\d))?",
    re.IGNORECASE,
)
_SYMBOL = re.compile(r"\(([A-Z]{1,5}(?:[./][A-Z])?)\)")
_HOLDING_KINDS = {
    "core account": AssetKind.CASH,
    "mutual funds": AssetKind.FUND,
    "exchange traded products": AssetKind.ETF,
    "stocks": AssetKind.STOCK,
    "bonds": AssetKind.OTHER,
    "options": AssetKind.OTHER,
    "other": AssetKind.OTHER,
}
_TRADE = re.compile(
    r"(?P<name>.+?) (?=\S*\d)[0-9A-Z]{9} (?P<action>[A-Za-z][A-Za-z ]+?)"
    r" (?P<quantity>-?[\d,]*\.\d{3}) \$?(?P<price>[\d,]*\.\d+)"
)
_ACTIONS = {
    "you bought": "Buy",
    "you sold": "Sell",
    "reinvestment": "Reinvest",
    "transferred from": "Transfer in",
    "transferred to": "Transfer out",
}

_TRADES = "securities bought & sold"
_INCOME = "dividends, interest & other income"
_CORE_FUND = "core fund activity"  # repeats every other section from the cash side
_PENDING = "trades pending settlement"  # listed again once they settle
_CARD = "debit card activity"
# Money or shares that move between the user's own accounts.
_OWN_TRANSFERS = {"exchanges in", "exchanges out", "transfers between fidelity accounts"}
_SECTIONS = {
    _TRADES, _INCOME, _CORE_FUND, _PENDING, _CARD,
    "deposits", "withdrawals", "exchanges in", "exchanges out", "checking activity",
    "bill payments", "contributions", "distributions", "fees and charges", "taxes withheld",
    "other activity in", "other activity out", "transfers between fidelity accounts",
}


_ROW_ALIGNMENT = 2  # points; rows that break down another one are indented more
_NAME_INDENT = 8  # points; the second line of a name can be indented a little


@dataclass
class _Section:
    name: str
    lines: list[Line] = field(default_factory=list)
    total_cents: int | None = None


class FidelityParser(StatementParser):
    def matches(self, document: StatementDocument) -> bool:
        text = _normalize(document.text)
        return "fidelity brokerage services" in text and "investment report" in text

    def parse(self, document: StatementDocument) -> list[ParsedStatement]:
        period = find_period(document.text, longest=366)
        if period is None:
            raise ParseError("Could not find the dates this statement covers.")
        accounts = _lines_by_account(document)
        if not accounts:
            raise ParseError("Could not find the account number.")
        # Monthly reports mention the year-end report in their notes, but not as a title.
        is_summary = any(_YEAR_END_TITLE.fullmatch(line.text) for line in document.lines)
        return [
            _read_account(
                last4, lines, period, _account_type(document, last4, len(accounts)), is_summary
            )
            for last4, lines in accounts.items()
        ]


def _normalize(text: str) -> str:
    return " ".join(text.lower().split())


def _lines_by_account(document: StatementDocument) -> dict[str, list[Line]]:
    last4_by_page = {}
    for line in document.lines:
        if match := _ACCOUNT_HEADER.match(line.text):
            last4_by_page.setdefault(line.page, match[1])
    accounts: dict[str, list[Line]] = {}
    for line in document.lines:
        if line.page in last4_by_page:
            accounts.setdefault(last4_by_page[line.page], []).append(line)
    return accounts


def _account_type(document: StatementDocument, last4: str, account_count: int) -> AccountType:
    """Cash management accounts are used like checking accounts. The others invest."""
    for line in document.lines:
        is_this_account = account_count == 1 or re.search(rf"{last4}\b", line.text)
        if is_this_account and "cash management account" in _normalize(line.text):
            return AccountType.CHECKING
    return AccountType.INVESTMENT


def _read_account(
    last4: str,
    lines: list[Line],
    period: tuple[date, date],
    account_type: AccountType,
    is_summary: bool,
) -> ParsedStatement:
    statement = ParsedStatement(
        institution="Fidelity",
        account_type=account_type,
        account_last4=last4,
        period_start=period[0],
        period_end=period[1],
    )
    statement.holdings.extend(_read_holdings(lines, statement.warnings))
    statement.performance.extend(_read_performance(lines, period, statement.warnings))
    if is_summary:
        statement.notes.append("This is a year-end summary, which lists no transactions.")
        return statement

    all_cash_cents = 0
    core_fund_cents = 0
    income: list[ParsedTransaction] = []
    reinvested: list[int] = []
    for section in _read_sections(lines):
        if section.name == _PENDING:
            continue
        if section.name == _CORE_FUND:
            core_fund_cents += section.total_cents or 0
            continue
        if section.name in {_TRADES, _INCOME, *_OWN_TRANSFERS}:
            trades = _read_trades(section, period[1], statement.holdings)
            statement.trades.extend(trades)
        if section.name == _TRADES:
            all_cash_cents += section.total_cents or 0
            if sum(item.amount_cents for item in trades) != section.total_cents:
                statement.warnings.append("Some of the trades could not be read.")
            continue
        items = _read_transactions(section, period[1])
        found_cents = sum(item.amount_cents for item in items)
        all_cash_cents += found_cents
        if section.total_cents is None or found_cents != section.total_cents:
            statement.warnings.append(
                f"The transactions under {section.name} do not add up to the printed total."
            )
        for item in items:
            if section.name in _OWN_TRANSFERS:
                statement.transactions.append(replace(item, category=TRANSFER))
            elif section.name != _INCOME:
                statement.transactions.append(item)
            elif "reinvest" in item.description.lower():
                reinvested.append(item.amount_cents)
            else:
                income.append(replace(item, category="Income"))
    statement.transactions.extend(without_reinvested(income, reinvested))

    # All cash passes through the core fund, so this also notices a section that was missed.
    if all_cash_cents != core_fund_cents:
        statement.warnings.append(
            f"The activity of account {last4} is off from its core fund by "
            f"${abs(all_cash_cents - core_fund_cents) / 100:,.2f}."
        )
    return statement


def _read_sections(lines: list[Line]) -> list[_Section]:
    sections: list[_Section] = []
    current: _Section | None = None
    left_edge: tuple[int, float] | None = None  # of the card table, beside its summary

    for line in lines:
        if left_edge and line.page == left_edge[0]:
            words = tuple(word for word in line.words if word.x0 >= left_edge[1])
            if not words:
                continue
            line = replace(line, words=words)
        title = _normalize(line.text).replace("(continued)", "").strip()
        if title.endswith(_CARD) and not find_amounts(line):
            left_edge = (line.page, line.words[-3].x0 - 2)
            title = _CARD
        if title in _SECTIONS:
            # A section that continues on the next page repeats its title.
            if current is None or current.name != title:
                current = _Section(title)
                sections.append(current)
        elif current and title.startswith(_closing_line(current.name)):
            amounts = find_amounts(line)
            current.total_cents = _signed(amounts[-1]) if amounts else 0
            current = None
        elif current and not is_date_range(line.text):  # the page header shows the period
            current.lines.append(line)
    return sections


def _read_performance(
    lines: list[Line], period: tuple[date, date], warnings: list[str]
) -> list[ParsedPerformance]:
    """Read the table that explains the change in the account's value.

    Monthly reports have a column for the period and one for the year to date. Year-end
    reports have only one. Rows without activity can be left out.
    """
    table: list[Line] = []
    for line in lines:
        title = _normalize(line.text)
        if title.startswith("beginning account value"):
            table = [line]
        elif table:
            # Indented rows only break down the row above them.
            if abs(line.words[0].x0 - table[0].words[0].x0) < _ROW_ALIGNMENT:
                table.append(line)
            if title.startswith("ending account value"):
                break
    else:
        return []

    count = len(find_amounts(table[0])[:2])
    opening, *changes, closing = (read_values(line.text, count) for line in table)
    is_gain = [
        _normalize(line.text).startswith("change in investment value") for line in table[1:-1]
    ]
    starts = [period[0], period[1].replace(month=1, day=1)][:count]
    periods = [
        ParsedPerformance(
            start=start,
            end=period[1],
            opening_cents=opening[index],
            # Additions, subtractions and transfers between accounts.
            added_cents=sum(
                values[index] for values, gain in zip(changes, is_gain, strict=True) if not gain
            ),
            gain_cents=sum(
                values[index] for values, gain in zip(changes, is_gain, strict=True) if gain
            ),
            closing_cents=closing[index],
        )
        for index, start in enumerate(starts)
    ]
    if not all(is_balanced(item) for item in periods):
        warnings.append(UNBALANCED)
        return []
    return list(dict.fromkeys(periods))  # in January, both columns are the same


def _read_holdings(lines: list[Line], warnings: list[str]) -> list[ParsedHolding]:
    holdings: list[ParsedHolding] = []
    in_section = False
    has_cost = False
    kind = AssetKind.OTHER
    open_name: tuple[float, float] | None = None  # edges of a name that may continue below
    for line in lines:
        title = _normalize(line.text).replace("(continued)", "").strip()
        if title == "holdings":
            in_section = True
        elif not in_section:
            continue
        elif title.startswith("total holdings"):
            amounts = find_amounts(line)
            if amounts and amounts[0].cents != sum(item.value_cents for item in holdings):
                warnings.append("The holdings do not add up to the printed total.")
            return holdings
        elif title in _HOLDING_KINDS:
            kind = _HOLDING_KINDS[title]
            open_name = None
        elif title.startswith("description"):
            has_cost = "cost" in title
        elif title.startswith("total"):
            open_name = None
        elif match := _HOLDING.match(line.text):
            name = match["name"]
            cost = match["cost"] if has_cost else None
            holdings.append(
                ParsedHolding(
                    kind=kind,
                    name=_SYMBOL.sub("", name).strip(),
                    symbol=_find_symbol(name),
                    quantity=to_number(match["quantity"]),
                    price=to_number(match["price"]),
                    value_cents=to_cents(match["value"]),
                    cost_cents=to_cents(cost) if cost else None,
                )
            )
            open_name = (line.words[0].x0, line.span(match.end("name") + 1, match.end())[0])
        elif open_name and abs(line.words[0].x0 - open_name[0]) < _NAME_INDENT:
            rest = " ".join(word.text for word in line.words if word.x1 < open_name[1])
            if holdings[-1].symbol or rest.startswith(("--", "NOT ")):
                open_name = None
                continue
            holdings[-1] = replace(
                holdings[-1],
                name=_SYMBOL.sub("", f"{holdings[-1].name} {rest}").strip(),
                symbol=_find_symbol(rest),
            )
    if holdings:
        warnings.append("The total of the holdings was not found.")
    return holdings


def _find_symbol(text: str) -> str | None:
    symbols = _SYMBOL.findall(text)
    return symbols[-1] if symbols else None


def _read_trades(
    section: _Section, period_end: date, holdings: list[ParsedHolding]
) -> list[ParsedTrade]:
    trades = []
    for line in section.lines:
        dated = leading_date(line.text)
        match = _TRADE.match(dated[1]) if dated else None
        trade_date = dated[0].resolve(period_end) if dated else None
        amounts = find_amounts(line)
        if not (match and trade_date and (amounts or _moves_no_cash(line))):
            continue
        name = match["name"].split(" TRADE DATE")[0]
        action = match["action"].strip()
        trades.append(
            ParsedTrade(
                date=trade_date,
                action=_ACTIONS.get(action.lower(), action),
                name=name,
                symbol=_symbol_for(name, holdings),
                quantity=to_number(match["quantity"]),
                price=to_number(match["price"]),
                amount_cents=0 if _moves_no_cash(line) else _signed(amounts[-1]),
            )
        )
    return trades


def _symbol_for(name: str, holdings: list[ParsedHolding]) -> str | None:
    """Trades name a security without its symbol, so look it up in the holdings."""
    symbols = {
        item.symbol for item in holdings if _normalize(item.name).startswith(_normalize(name))
    }
    return symbols.pop() if len(symbols) == 1 else None


def _closing_line(section: str) -> str:
    return f"net {section}" if section == _TRADES else f"total {section}"


def _read_transactions(section: _Section, period_end: date) -> list[ParsedTransaction]:
    rows = read_rows(
        StatementDocument(_cash_lines(section.lines)), Vocabulary(frozenset(), frozenset()), period_end
    )
    transactions = []
    for row in rows:
        security = _SECURITY.match(row.description)
        description = (
            f"{security['name']} {security['kind'].strip()}" if security else row.description
        )
        transactions.append(ParsedTransaction(row.date, description, _signed(row.amount)))
    return transactions


def _moves_no_cash(line: Line) -> bool:
    """Whether the amount, which is the last column, is a dash, as when shares are moved."""
    return line.words[-1].text == "-"


def _cash_lines(lines: list[Line]) -> list[Line]:
    """Leave out rows that move only shares, with the lines below them.

    Those lines state the value of the shares, which would be mistaken for an amount.
    """
    kept = []
    skipping = False
    for line in lines:
        if leading_date(line.text):
            skipping = _moves_no_cash(line)
        if not skipping:
            kept.append(line)
    return kept


def _signed(amount: Amount) -> int:
    return -amount.cents if amount.mark == "-" else amount.cents
