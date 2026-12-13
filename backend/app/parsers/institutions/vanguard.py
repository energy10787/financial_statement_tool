"""Vanguard brokerage statements, monthly and year-to-date."""

import re
from dataclasses import dataclass, replace
from datetime import date, timedelta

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
from app.parsers.investments import UNBALANCED, is_balanced, read_values, to_number, without_reinvested
from app.parsers.text import Line, find_amounts, leading_date, read_date, trailing_amounts
from app.services.categorize import TRANSFER

_ACCOUNT = re.compile(r"Vanguard Brokerage Account\s*-\s*\S*?(\d{4})\b", re.IGNORECASE)
_STATEMENT_DATE = re.compile(
    r"([A-Z][a-z]+ \d{1,2}, \d{4}), (?:monthly|quarterly|year-to-date)[a-z ]* statement"
)
_MONEY = r"-?\$?[\d,]*\.\d{2}"
# Symbol, name, unrealized gain and total cost (monthly statements only), quantity, price,
# and the balance at the start and the end of the period.
_HOLDING = re.compile(
    rf"(?:(?P<symbol>[A-Z]{{1,5}})\s+)?(?P<name>[A-Z].*?)"
    rf"(?:\s+(?:{_MONEY}|-)\s+(?P<cost>{_MONEY}|-))?\s+(?P<quantity>[\d,]*\.\d{{4}})"
    rf"\s+\$?(?P<price>[\d,]*\.\d{{2,4}})\s+(?:{_MONEY}|-)\s+(?P<value>{_MONEY}|-)"
)
_HOLDING_KINDS = {
    "sweep program": AssetKind.CASH,
    "mutual funds": AssetKind.FUND,
    "etfs": AssetKind.ETF,
    "stocks": AssetKind.STOCK,
    "bonds": AssetKind.OTHER,
}
_ACTIONS = {"reinvestment": "Reinvest"}
_VALUE_ON = re.compile(r"Value on ([A-Z][a-z]+ \d{1,2}, \d{4})")
_INCOME = re.compile(r"dividend|interest|capital gain", re.IGNORECASE)
_FUNDS = re.compile(r"\bfunds\b|withdrawal|deposit|transfer|contribution|distribution", re.IGNORECASE)


@dataclass
class _Row:
    date: date
    name: str
    kind: str
    cents: int
    symbol: str | None
    quantity: float | None
    price: float | None


class VanguardParser(StatementParser):
    def matches(self, document: StatementDocument) -> bool:
        text = " ".join(document.text.split())
        return "Vanguard Brokerage Services" in text and bool(_STATEMENT_DATE.search(text))

    def parse(self, document: StatementDocument) -> list[ParsedStatement]:
        text = " ".join(document.text.split())
        end = read_date(_STATEMENT_DATE.search(text)[1]).resolve(date.max)
        last4s = set(_ACCOUNT.findall(text))
        if len(last4s) != 1:
            raise ParseError(
                "Vanguard statements are only supported if they cover one brokerage account."
            )
        rows = _read_completed(document.lines, end)
        income = [
            ParsedTransaction(row.date, f"{row.name} {row.kind}", row.cents, "Income")
            for row in rows
            if _INCOME.search(row.kind)
        ]
        reinvested = [row.cents for row in rows if row.kind.lower().startswith("reinvest")]
        moved = [
            ParsedTransaction(row.date, f"{row.kind} {row.name}", row.cents, TRANSFER)
            for row in rows
            if _FUNDS.search(row.kind)
        ]
        statement = ParsedStatement(
            institution="Vanguard",
            account_type=AccountType.INVESTMENT,
            account_last4=last4s.pop(),
            # Year-to-date statements also list only the last month's transactions.
            period_start=end.replace(day=1),
            period_end=end,
            transactions=moved + without_reinvested(income, reinvested),
        )
        statement.holdings.extend(_read_holdings(document.lines, statement.warnings))
        statement.trades.extend(
            ParsedTrade(
                date=row.date,
                action=_ACTIONS.get(row.kind.lower(), row.kind),
                name=row.name,
                symbol=row.symbol,
                quantity=row.quantity,
                price=row.price,
                amount_cents=row.cents,
            )
            for row in rows
            if row.quantity is not None
        )
        statement.performance.extend(_read_performance(document.lines, statement.warnings))
        change = _sweep_change(document.lines)
        if change is None:
            statement.warnings.append("The settlement fund's balances were not found.")
        elif change != sum(row.cents for row in rows):
            difference = abs(change - sum(row.cents for row in rows))
            statement.warnings.append(
                f"The transactions are off from the settlement fund's change in balance by "
                f"${difference / 100:,.2f}."
            )
        return [statement]


def _read_completed(lines: list[Line], end: date) -> list[_Row]:
    rows: list[_Row] = []
    in_section = False
    columns: dict[str, float] = {}
    for line in lines:
        title = line.text.lower()
        if title.startswith("completed transactions"):
            in_section = True
        elif title.startswith(("unsettled", "pending", "account activity", "disclosures")):
            in_section = in_section and title.startswith("account activity")
        elif in_section and "Transaction type" in line.text:
            columns = _find_columns(line)
        elif in_section and columns and (dated := leading_date(line.text)):
            amounts = trailing_amounts(line)
            row_date = dated[0].resolve(end)
            if amounts and row_date:
                cents = -amounts[-1].cents if amounts[-1].mark == "-" else amounts[-1].cents
                name = _text_between(line, columns["name"], columns["kind"])
                kind = _text_between(line, columns["kind"], columns["account"])
                symbol = _text_between(line, columns["symbol"], columns["name"])
                # The row ends with the quantity, price, fees and amount.
                quantity, price = (word.text for word in line.words[-4:-2])
                rows.append(
                    _Row(
                        row_date, name, kind, cents, symbol if symbol != "-" else None,
                        to_number(quantity), to_number(price),
                    )
                )
        elif rows and columns and in_section and not find_amounts(line):
            # The rest of the name, unless the text starts outside the name column.
            x0 = line.words[0].x0
            if columns["name"] - 2 <= x0 < columns["name"] + 4 and line.words[-1].x1 < columns["account"]:
                rows[-1].name += f" {line.text}"
    return rows


def _read_performance(lines: list[Line], warnings: list[str]) -> list[ParsedPerformance]:
    """Read the activity summary, from the value on one date to the value on another."""
    opening: tuple[date, int] | None = None
    added_cents = 0
    gain_cents = 0
    for line in lines:
        text = line.text
        [cents] = read_values(text, 1)
        if match := _VALUE_ON.match(text):
            day = read_date(match[1]).resolve(date.max)
            if opening is None:
                opening = (day, cents)
                continue
            period = ParsedPerformance(
                start=opening[0] + timedelta(days=1),
                end=day,
                opening_cents=opening[1],
                added_cents=added_cents,
                gain_cents=gain_cents,
                closing_cents=cents,
            )
            if is_balanced(period):
                return [period]
            warnings.append(UNBALANCED)
            return []
        if opening and text.startswith("Deposits and withdrawals"):
            added_cents += cents
        elif opening and text.startswith(("Change in value", "Dividends, interest")):
            gain_cents += cents
    return []


def _read_holdings(lines: list[Line], warnings: list[str]) -> list[ParsedHolding]:
    holdings: list[ParsedHolding] = []
    kind: AssetKind | None = None
    name_edges: tuple[float, float] | None = None
    unsettled_cents = 0
    account_cents = None
    for line in lines:
        title = line.text.lower()
        if title.startswith("account overview") and (amounts := find_amounts(line)):
            account_cents = -amounts[0].cents if amounts[0].mark == "-" else amounts[0].cents
        elif title.startswith("net credit/debit"):
            unsettled_cents = to_cents(title.split("=")[-1])
        elif title in _HOLDING_KINDS:
            kind = _HOLDING_KINDS[title]
            name_edges = None
        elif title.startswith("account activity"):
            kind = None
        elif kind is None:
            continue
        elif match := _HOLDING.fullmatch(line.text):
            cost = match["cost"]
            holdings.append(
                ParsedHolding(
                    kind=kind,
                    name=match["name"],
                    symbol=match["symbol"],
                    quantity=to_number(match["quantity"]),
                    price=to_number(match["price"]),
                    value_cents=0 if match["value"] == "-" else to_cents(match["value"]),
                    cost_cents=to_cents(cost) if cost and cost != "-" else None,
                )
            )
            name_edges = line.span(match.start("name"), match.end("name"))
        elif name_edges and abs(line.words[0].x0 - name_edges[0]) < 2 and not find_amounts(line):
            holdings[-1] = replace(holdings[-1], name=f"{holdings[-1].name} {line.text}")
            name_edges = None
    held_cents = sum(item.value_cents for item in holdings)
    if account_cents is None or held_cents + unsettled_cents != account_cents:
        warnings.append("The holdings do not add up to the value of the account.")
    return holdings


def _find_columns(header: Line) -> dict[str, float]:
    edges = {word.text: word.x0 for word in header.words}
    return {
        "symbol": edges["Symbol"],
        "name": edges["Name"], "kind": edges["Transaction"], "account": edges["Account"],
    }


def _text_between(line: Line, start: float, end: float) -> str:
    return " ".join(word.text for word in line.words if start - 2 <= word.x0 < end - 2)


def _sweep_change(lines: list[Line]) -> int | None:
    for line in lines:
        if line.text.lower().startswith("total sweep balance"):
            amounts = trailing_amounts(line)
            if len(amounts) == 2:
                opening, closing = (-a.cents if a.mark == "-" else a.cents for a in amounts)
                return closing - opening
    return None
