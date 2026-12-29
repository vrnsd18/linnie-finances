# Linnie Finances

See where your card spending goes, from a spreadsheet you already have.

![The dashboard, showing a month of invented spending by category](docs/dashboard.png)

Point it at an Excel (`.xlsx`) or Apple Numbers (`.numbers`) file of card transactions. It shows what you've spent this week, month or year, how that compares with the period before, a breakdown by category, and a searchable list of every transaction.

Everything stays on your computer. The app only reads your file. It never edits it, never uploads it, and works offline once it's installed.

It's built for one person and one file. If two people want to use it, each runs their own copy.

## Get it running

You need Python 3.10 or newer ([download](https://www.python.org/downloads/)).

1. On this page, choose **Code**, then **Download ZIP**, and unzip it.
2. Open a terminal in the unzipped folder. On a Mac, type `cd ` (with a space) in Terminal, drag the folder onto the window, and press Return.
3. Start the app.

**Mac or Linux**

```bash
bash start.sh
```

The first run takes a minute because it installs what the app needs into a `.venv` folder inside the project. After that, the same command opens the app. On a Mac you get a native window. On Linux, open http://127.0.0.1:5050 in your browser.

**Windows** (PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

Then open http://127.0.0.1:5050. Next time, you only need the last command.

4. Choose your file on the setup screen. In a browser, paste the file's full path instead.

The app remembers your file. Use **Change file** at the top right to switch.

## Try it without your own data

This makes a file of invented transactions:

```bash
.venv/bin/python scripts/generate_sample_data.py sample_data
```

On Windows, start the command with `.venv\Scripts\python`. Then choose `sample_data/sample_transactions.xlsx` on the setup screen.

## What your file needs

One row per transaction, with a header row and these four columns:

| Column | Other names that work | Example |
|---|---|---|
| Date | Transaction Date, Posted Date | 2026-03-14 |
| Card | Card Used, Payment Method, Account | Blue Visa |
| Merchant | Description, Payee, Vendor | Trader Joe's |
| Amount | Cost, Price, Total | 42.10 |

The order doesn't matter and extra columns are ignored. Rows it can't read are skipped. Purchases should be positive numbers, because negative ones are subtracted like refunds. Dates such as 03/04/2026 are read month first. Bank exports usually come as `.csv`: open the file in Excel, Numbers or Google Sheets and save it as `.xlsx` first.

## Change the categories

Categories come from a list of merchant names in [`app/categorize.py`](app/categorize.py), which leans toward US shops. Anything it doesn't recognize shows up as "Uncategorized". Add a merchant to one of the lines there and restart the app.

## Make a double-click Mac app

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt
bash packaging/build_app.sh
```

This creates `dist/Linnie Finances.app`, which you can drag to Applications. It's been tested on Apple Silicon Macs only.

The app isn't signed with an Apple developer account, so macOS may block it the first time, above all on a different Mac. Try to open it once, then go to **System Settings > Privacy & Security**, scroll down, and choose **Open Anyway**.

## Remove it

Delete the project folder, then the settings folder, which only holds your file's location, your display name and your last view:

- Mac: `~/Library/Application Support/Linnie Finances`
- Windows: `%APPDATA%\Linnie Finances`
- Linux: `~/.config/Linnie Finances`

## Work on it

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

[`AGENTS.md`](AGENTS.md) covers how the code is laid out and what to watch for.

## License

[MIT](LICENSE)
