# Linnie Finances

"Linnie Finances" is the name of the app - it is used by two people, Varun and Shachi, each tracking their own card spending without maintaining a manual spreadsheet by hand. Each person runs their own copy of the app, linked to their own `.numbers` file - Varun sees only Varun's spending, and Shachi sees only Shachi's spending. Neither user can see the other's spending within the app.

## The idea

Today, spending is tracked by hand in an Apple Numbers spreadsheet. The goal is to remove that manual step entirely:

1. Every Apple Pay transaction on a card automatically becomes a row in a `.numbers` file (via an iOS Shortcuts automation), synced through iCloud Drive.
2. A native macOS app reads that file directly (no upload/import step) and shows weekly/monthly dashboards: totals, per-merchant breakdown, per-card breakdown, and per-category breakdown (e.g. groceries, dining out, discretionary).
3. Both Varun and Shachi can download the app and run it on their own Mac, each pointed at their own separate `.numbers` file in their own iCloud - each of them sees only their own spending.

## Current scope (v1)

- **Card transactions only.** Bank account transactions are explicitly out of scope for v1 and parked as a v2 follow-up.
- **macOS app, not iOS/phone.** Phone access is a possible future step; the current focus is a native-feeling macOS app.
- **Zero paid tools.** No Apple Developer Program membership, no paid services. The app is distributed as a free, unsigned `.app` via GitHub Releases; running it requires one one-time approval per Mac via System Settings → Privacy & Security → "Open Anyway".
- **Spreadsheet stays the source of truth.** No database - the `.numbers`/`.xlsx` file itself is the durable store.

## Stack

- **Backend:** Flask (Python), reusing `openpyxl` (`.xlsx`) and `numbers-parser` (`.numbers`) for parsing.
- **Packaging:** PyInstaller + `pywebview`, producing a real double-click macOS `.app` (a native window, not a browser tab) with no Python/pip required on the target machine. Apple Silicon (arm64) only - both current users are on Apple Silicon Macs.
- **Data capture:** an iOS Shortcuts "Transaction" personal automation writes new purchases to a staging file in iCloud Drive; a background process merges them into the canonical spreadsheet using a single-writer, atomic-replace pattern to avoid file corruption or lost updates.

## Status

The core prototype (upload-and-view dashboard) is built and tested on an unmerged branch. Architecture, market alternatives, macOS packaging/distribution, and data-visualization patterns from comparable apps have all been researched. UI design is being developed separately as a design system; this repo will track implementation once that lands.

This repo currently exists to host source and documentation - implementation is still in progress.
