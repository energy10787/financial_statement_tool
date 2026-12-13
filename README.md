# Budget dashboard

A local dashboard that reads PDF bank and credit card statements. The PDFs and the
database stay in `data/` on this computer, and the servers only listen on `127.0.0.1`.

## Run it

Needs [uv](https://docs.astral.sh/uv/) and Node.js (`brew install uv node`).

```bash
python3 main.py
```

Then open http://127.0.0.1:5173. The dashboard is empty until you add statements. The API's own documentation is at
http://127.0.0.1:8750/docs.

To try it with made-up statements, create some and upload them from `sample_statements/`:

```bash
cd backend && uv run python -m app.demo
```

## Windows app

On GitHub, open **Actions > Windows app > Run workflow**. It builds `Budget Dashboard.exe`,
tests it on Windows, and offers it as a download on the page of the finished run. It needs no
installation, and contains no statements. The app keeps its own in
`%LOCALAPPDATA%\Budget Dashboard`, so replacing the `.exe` with a newer one keeps the data.

Windows warns about apps from unknown publishers, because the app is not signed. Choose
**More info > Run anyway**.

`backend/app/desktop.py` runs the dashboard in a window, and `packaging/` turns it into one
file. A Windows app can only be built on Windows, but the same steps on a Mac make a
Mac version, which is useful for testing.

## How a statement becomes a dashboard

1. `backend/app/services/pdf.py` extracts the words of each page and their positions.
2. `backend/app/parsers/registry.py` chooses a reader. `parsers/general/` has one for bank
   statements and one for credit cards, which work for any institution.
3. The reader finds the transaction rows, the period, the account and the balances, and
   works out which amounts are money in or money out.
4. `backend/app/services/ingest.py` checks that the transactions add up to the change in
   balance, adds categories, and stores everything in SQLite.
5. `backend/app/routers/dashboard.py` totals it, using the rules in
   `backend/app/services/spending.py`.

Categories are guessed from the description (`services/categorize.py`). Changing one in the
transaction list applies to every transaction of that merchant, and is remembered for future
statements. Transfers between accounts are not spending.

Card payments are not spending, because the purchases they pay for already are. They are
recognized by name, or by matching a payment a card received (`services/card_payments.py`).

A statement that does not add up, or that has no balances to check against, is still
imported, and marked "Needs review" with the reason.

The general readers expect US dates and amounts, rows that start with a date, and one
account per PDF. Scanned PDFs have no text, so they are not supported.

`parsers/institutions/` has parsers for layouts the general readers cannot handle:

- **Fidelity** investment reports, including PDFs that cover several accounts. Year-end
  reports list no transactions, but their holdings are imported.
- **Vanguard** brokerage statements.

For investment accounts, only deposits, withdrawals, card purchases and income that was not
reinvested count in the budget, because buying shares is not spending. Holdings and trades
are on the Investments page, which shows each account as of its latest statement. Its chart
has a point for every statement, so more statements make it more detailed.

Gain or loss by month and year to date comes from the summary each statement prints, which
keeps deposits and withdrawals apart from gains. Vanguard's monthly statements have no year
to date, so it is added up if there is a statement for every month since January.

## When a statement is read wrong

On the Statements page, **Details** shows the balances that were found, the printed totals
that differ from the transactions, and lines that look like a transaction but were skipped.
Totals and skipped lines are only available for the general readers.

**Save report** writes a text file with the layout of the statement. Digits become 9, and
letters become x except in common statement words (`services/diagnosis.py` lists them), so it
can be shared without the PDF. Lengths of names and amounts stay visible. Read it first.

To see the statement itself as the reader does, without masking:

```bash
cd backend && uv run python -m app.inspect_pdf path/to/statement.pdf
```

If a layout is too unusual for the general readers, add a parser for that institution.
Copy `backend/app/parsers/institutions/_template.py` to a new file in the same folder and
follow the steps at the top. It is used instead of the general readers when it matches.

## Test

```bash
cd backend && uv run pytest
```
