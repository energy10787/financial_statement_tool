"""Create made-up statements to try the app with: uv run python -m app.demo"""

from pathlib import Path

from fpdf import FPDF

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "sample_statements"

# A cell is text with its left edge in millimeters, or its right edge if negative.
Cell = tuple[int, str]
Item = tuple[int, str, int]  # day of the month, description, cents


def draw_pdf(lines: list[list[Cell]], font_size: int = 9) -> bytes:
    pdf = FPDF()
    pdf.set_font("Helvetica", size=font_size)
    line_height = font_size * 0.55
    y = pdf.h
    for line in lines:
        if y > pdf.h - 20:
            pdf.add_page()
            y = 20
        for x, text in line:
            left = x if x >= 0 else -x - pdf.get_string_width(text)
            pdf.text(left, y, text)
        y += line_height
    return bytes(pdf.output())


def money(cents: int) -> str:
    return f"{'-' if cents < 0 else ''}${abs(cents) / 100:,.2f}"


def checking_pdf(year: int, month: int, opening: int, items: list[Item], last4: str = "1001",
                 closing: int | None = None) -> bytes:
    """A bank statement with separate columns for money out, money in and the balance.

    Pass closing only to create a statement whose balances do not add up.
    """
    balance = opening
    rows: list[list[Cell]] = []
    for day, description, cents in items:
        balance += cents
        column = -150 if cents < 0 else -125
        rows.append([
            (15, f"{month:02}/{day:02}"), (32, description),
            (column, f"{abs(cents) / 100:,.2f}"), (-180, f"{balance / 100:,.2f}"),
        ])
    return draw_pdf([
        [(15, "Example Bank")],
        [(15, "Everyday Checking"), (110, f"Account number: XXXX XXXX {last4}")],
        [(15, f"Statement period {month:02}/01/{year} - {month:02}/28/{year}")],
        [],
        [(15, "Beginning balance"), (-80, money(opening))],
        [(15, "Ending balance"), (-80, money(balance if closing is None else closing))],
        [],
        [(15, "Date"), (32, "Description"), (-125, "Deposits"), (-150, "Withdrawals"),
         (-180, "Balance")],
        *rows,
    ])


def card_pdf(year: int, month: int, opening: int, items: list[Item], last4: str = "4242") -> bytes:
    """A credit card statement with sections, where purchases are positive."""
    def rows(selected: list[Item]) -> list[list[Cell]]:
        return [
            [(15, f"{month:02}/{day:02}"), (32, description), (-180, money(-cents))]
            for day, description, cents in selected
        ]

    return draw_pdf([
        [(15, "Example Bank Rewards Card"), (110, f"Account ending in {last4}")],
        [(15, f"Opening/Closing Date {month:02}/01/{year} - {month:02}/28/{year}")],
        [],
        [(15, "Previous Balance"), (-80, money(-opening))],
        [(15, "New Balance"), (-80, money(-opening - sum(item[2] for item in items)))],
        [(15, "Minimum Payment Due"), (-80, "$25.00")],
        [(15, "Credit Limit"), (-80, "$5,000.00")],
        [],
        [(15, "Date"), (32, "Description"), (-180, "Amount")],
        [(15, "PAYMENTS AND OTHER CREDITS")],
        *rows([item for item in items if item[2] > 0]),
        [(15, "PURCHASES")],
        *rows([item for item in items if item[2] < 0]),
    ])


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    checking_balance = 250_000
    for index, month in enumerate((8, 9, 10, 11)):
        card: list[Item] = [
            (3, "CORNER GROCERY", -14_250 - index * 1_830),
            (7, "MORNING COFFEE", -1_275),
            (12, "CITY FUEL", -4_630 - index * 410),
            (16, "NOODLE RESTAURANT", -5_840 + index * 620),
            (21, "BOOKSHOP", -3_199),
            (24, "BOOKSHOP REFUND", 1_599),
        ]
        owed = -sum(cents for _, _, cents in card)
        card.append((27, "PAYMENT RECEIVED", owed))
        checking: list[Item] = [
            (1, "RENT", -145_000),
            (5, "CITY ELECTRIC", -8_120 - index * 540),
            (15, "ACME PAYROLL", 320_000),
            (27, "CARD PAYMENT 4242", -owed),
        ]
        suffix = f"2026-{month:02}.pdf"
        (OUTPUT_DIR / f"example_card_{suffix}").write_bytes(card_pdf(2026, month, 0, card))
        (OUTPUT_DIR / f"example_checking_{suffix}").write_bytes(
            checking_pdf(2026, month, checking_balance, checking)
        )
        checking_balance += sum(cents for _, _, cents in checking)
    print(f"Wrote sample statements to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
