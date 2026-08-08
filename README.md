# Linnie Finances

"Linnie Finances" is the name of the app - it is used by two people, Varun and Shachi, each tracking their own card spending without maintaining a manual spreadsheet by hand. Each person runs their **own separate copy** of the app, linked to their **own separate** `.numbers` file - Varun sees only Varun's spending, and Shachi sees only Shachi's spending. There is no combined view, and no way to see the other person's transactions from inside the app.

## What it does

Linnie Finances is a small Mac app that reads a spreadsheet of your card transactions (an Apple Numbers file, or an Excel file) and shows you a dashboard: how much you've spent this week/month/year, how that compares to the period before, a breakdown by category (groceries, dining out, transport, etc.), and a full searchable list of every transaction.

It never edits your spreadsheet, never uploads anything anywhere, and doesn't need an internet connection to run. Your spreadsheet stays exactly where it already is (for example, in iCloud Drive) - the app just reads it.

**v1 scope:** card transactions only. Bank-account transactions are a future step.

---

## Installing the app (for Shachi, or anyone who just wants to run it)

You don't need to know how to code to install and use this. You need two things from whoever built the app for you (probably Varun): the **`Linnie Finances.app`** file, and your own `.numbers` (or `.xlsx`) file with your card transactions in it.

### 1. Get the app onto your Mac

Have it sent to you however's easiest - AirDrop, a USB drive, a shared folder. Once you have `Linnie Finances.app`, **drag it into your Applications folder.**

### 2. Open it for the first time

Because this app isn't distributed through the Mac App Store, macOS will refuse to open it the first time, with a message like *"Apple could not verify 'Linnie Finances' is free of malware."* This is expected - it happens to every app that isn't sold through Apple, and it's a one-time thing per Mac. Here's how to get past it:

1. Try to open the app (double-click it in Applications). You'll see the warning - click **Done** or **OK** to dismiss it.
2. Open **System Settings**.
3. Click **Privacy & Security** in the sidebar, then scroll down.
4. You'll see a line about `Linnie Finances` being blocked. Click **Open Anyway**.
5. macOS will ask you to confirm one more time - click **Open**.

That's it. From now on, `Linnie Finances` opens normally with a regular double-click, just like any other app.

> If you're on an older Mac and don't see this in System Settings, look for "Security & Privacy" in System Preferences instead - the idea is the same, just an older name for the same screen.

### 3. First-time setup, inside the app

The very first time the app opens, it'll show a simple **setup screen** instead of a dashboard, since it doesn't know where your transactions live yet:

1. Click **Choose file…** and pick your `.numbers` (or `.xlsx`) transaction file using the file picker that opens.
2. Optionally, type your name in - the app will use it for a small "Hey \[name\]" greeting. Totally optional.
3. Click **Continue**.

From then on, the app remembers your file and opens straight to your dashboard every time. If you ever want to point it at a different file, click **Change file** in the top-right corner of the app.

### What your transaction file needs to look like

A spreadsheet with one row per transaction and, at minimum, columns for **date**, **card**, **merchant**, and **amount** (the exact column names don't matter much - "Card Used," "Payment Method," and "Card" are all recognized, for example). Both `.numbers` and `.xlsx` files work.

---

## Building the app from source (for developers)

This section is for whoever maintains the app (building a new version, or preparing a copy to hand off to the other person). It assumes some familiarity with the command line.

### Requirements

- A Mac with Apple Silicon (M1/M2/M3/etc.) - v1 only builds for Apple Silicon, since that's what both real users have.
- Python 3.10+.

### Set up a dev environment

```bash
git clone <this repo>
cd linnie-finances
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

### Run it unpackaged, for iterating quickly

```bash
python run.py
```

This starts a plain local web server at `http://127.0.0.1:5000` and opens in a **browser tab**, not a native window - useful for quick iteration, but it's not the real packaged experience (the native macOS file picker on the setup screen isn't available here either; there's a dev-only fallback text field instead). To see the real native-window experience without a full rebuild:

```bash
python desktop.py
```

### Run the tests

```bash
pytest
```

### Build the real `.app`

```bash
./packaging/build_app.sh
```

This runs PyInstaller and produces `dist/Linnie Finances.app` - a self-contained double-click app that doesn't need Python installed on the machine it runs on. Try it with `open "dist/Linnie Finances.app"`.

The build is unsigned and not notarized (no paid Apple Developer account is used anywhere in this project), so the built app needs the same one-time "Open Anyway" step described above, even on the Mac that built it. Once approved, it opens normally forever after on that Mac.

There's currently no automated release pipeline - building and sharing the `.app` (AirDrop, a shared drive, etc.) is a manual step. A GitHub Release build step is a reasonable future improvement, not something v1 does.

### Generating sample data

`scripts/generate_sample_data.py` writes synthetic `.xlsx`/`.numbers` fixtures (never real transaction data) to a directory of your choosing - handy for testing the dashboard without pointing it at a real file:

```bash
python scripts/generate_sample_data.py /tmp/some-folder
```

### Where things live

- `app/` - the Flask backend: parsing (`excel_parser.py`), categorization (`categorize.py`), aggregation (`aggregate.py`), the mtime-gated read cache (`cache.py`), local preferences (`config.py`), and HTTP routes (`routes.py`).
- `app/templates/`, `app/static/` - the two screens (Dashboard/Ledger via `dashboard.html` + `app.js`, first-launch Setup via `setup.html` + `setup.js`) and shared styling (`style.css`). No CDN dependencies - the packaged app has no guaranteed internet access, so everything it needs ships inside the bundle.
- `desktop.py` - the real app entry point: starts Flask on a background thread, opens a native `pywebview` window pointed at it. This is what gets packaged.
- `run.py` - a plain-Flask dev entry point (browser tab, not a native window).
- `packaging/build_app.sh` - the PyInstaller build script.
- `tests/` - pytest suite covering parsing, categorization, aggregation, caching, config persistence, and the HTTP API.

See `AGENTS.md` for more implementation detail and known sharp edges.
