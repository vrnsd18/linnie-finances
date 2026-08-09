# Project agent memory

This file is the project's committed home for project-intrinsic agent knowledge: build, test, release, architecture, and sharp-edge notes that should travel with the code.

## Linnie Finances (v1)

A native macOS `.app` (Flask backend + `pywebview` native window, packaged with PyInstaller) that reads a captain-configured `.numbers`/`.xlsx` transaction file and shows a spending Dashboard and a searchable Ledger. See `README.md` for install/build instructions and product framing.

**Hard product constraint - do not violate:** no combined/household view, ever. Each person (Varun, Shachi) runs their own separate installed copy of the app, pointed at their own separate file. Never add a `personFilter`, a "both" toggle, or any per-transaction "who made this" field - this was explicitly reviewed and rejected by the captain. If a future task seems to call for it, that's a needs-decision, not a green light.

### Architecture

- `app/config.py` - local preferences (`~/Library/Application Support/Linnie Finances/config.json`, path override-able via `LINNIE_FINANCES_CONFIG_DIR` for tests): the configured file path, display name, last-viewed tab/period. Writes are atomic (temp file + `os.replace()`). `is_configured()` gates whether `/` renders the setup screen or the dashboard shell.
- `app/excel_parser.py` - column-detection-by-header-synonym parsing for both `.xlsx` (openpyxl) and `.numbers` (numbers-parser), both read directly from a filesystem path (no upload/stream path exists in v1 - the app reads a *configured* file, it doesn't accept uploads). Resolves each row's `(category, subcategory)` via `app.categorize.categorize()` at parse time.
- `app/categorize.py` - ordered, first-match-wins regex rules mapping merchant text to `(category, subcategory)`, explicit `"Uncategorized"` fallback. Plain-Python, hand-editable; add a rule as a one-line diff.
- `app/aggregate.py` - `group_by_period()` (week/month/year totals actually present in the data) and `get_dashboard()` (calendar-anchored single-period summary with delta-vs-prior-period, recent transactions, category/merchant/card breakdowns - used by the Dashboard screen; independent of whether any transaction exists in that period, so "this week so far, $0 spent" renders correctly).
- `app/cache.py` - `os.path.getmtime()`-gated parse cache (`WorkbookCache`); the dashboard/ledger routes only re-parse when the configured file's mtime has actually changed. No `watchdog` dependency, per the standing "don't over-engineer for this data volume" guidance.
- `app/routes.py` - `/` and `/setup` render templates server-side (setup vs. dashboard shell) based on `is_configured()`; `/api/config`, `/api/dashboard`, `/api/transactions` are the JSON API the frontend polls.
- `app/templates/` + `app/static/` - two screens (`setup.html`/`setup.js`, `dashboard.html`/`app.js`) sharing `style.css`. Vanilla JS, no build step, **no CDN dependencies of any kind** - the packaged app has no guaranteed internet access, so every asset must ship inside `app/static/`.
- `desktop.py` - the real entry point PyInstaller packages: starts Flask on a background thread bound to `127.0.0.1`, opens a native window via `pywebview`. `Api.choose_numbers_file()` is the *only* thing bridged to JS via `js_api` - it opens the native file dialog and returns a path; everything else (persisting it, reading/aggregating) goes through the normal HTTP API so it stays testable without a real window.
- `run.py` - separate plain-Flask dev entry point (browser tab, not a native window); the setup screen's native file picker isn't available there (there's a clearly-labeled dev-only manual path fallback in `setup.js`).

### Build, test, package

- `pytest` from repo root (root `conftest.py` puts the repo root on `sys.path`, and autouse-redirects `LINNIE_FINANCES_CONFIG_DIR` to a scratch dir so tests never touch a real user's preferences file).
- `./packaging/build_app.sh` - PyInstaller `--windowed` build, Apple Silicon (arm64) only (both real users are on Apple Silicon; v1 deliberately doesn't build universal2/Intel). Produces `dist/Linnie Finances.app`. The build is ad-hoc signed (no paid Apple Developer account anywhere in this project) - see README's "Open Anyway" instructions, which apply even to a locally-built copy.
- `scripts/generate_sample_data.py` - synthetic `.xlsx`/`.numbers` fixture generator (never real data), covers every category/subcategory in `app/categorize.py`'s default rules plus one deliberately-unmatched merchant.

### Sharp edges found during v1 development

- **Real `.numbers` file column shape**: the captain's actual transaction file has headers `Date`, `Card`, `"Merchant "`, `"Amount "` (trailing spaces on two headers) plus several trailing empty columns. `excel_parser._normalize_header()` already strips whitespace, and row-parsing already tolerates a header row longer than the data cells - this is exercised by `tests/test_numbers_parser.py`. If parsing ever needs debugging against the real file again, `Apple pay-Txns.numbers` (or wherever the captain keeps it, e.g. `~/Documents/Budget/`) is gitignored and outside any worktree by default - only read its column *headers*/shape for debugging, never its financial values (never quote real numbers in commits/PRs/this file).
- **No card-vs-bank distinction in v1's real data**: the real file has no account/source column (no `Credit_*`/`Bank_*`-style prefix, just a single `Card` column with card names). v1 does not filter/invent such a distinction - it treats the whole file as card transactions, per explicit instruction not to invent a distinction the data doesn't have. If a future automated-capture pipeline adds bank-account rows to the same file, filtering logic will need to be added then, not before.
- **PyInstaller + pywebview + Flask on macOS, hang-on-launch pitfall**: repeatedly rebuilding and relaunching a `.app` under the *same* `CFBundleIdentifier` during iterative dev/testing can leave stale/corrupted state in `~/Library/WebKit/<bundle-id>/` (pywebview's WKWebView per-bundle-ID persistent storage), which makes every subsequent launch of that bundle identifier hang indefinitely (Flask's own startup banner prints, but the process never actually finishes binding/serving). This is a local dev-machine artifact from rapid rebuild/relaunch cycles reusing one identifier, not a code defect - `rm -rf ~/Library/WebKit/com.linniefinances.app` and relaunch if this is ever hit again while iterating on packaging. `desktop.py`'s `_wait_for_server()` has more detail and is a reasonable defensive wait either way, but this WebKit-state issue is the thing to check first if a rebuilt dev `.app` ever seems to hang on launch.
- **No CDN assets anywhere in `app/static/`/`app/templates/`**: the packaged app has no guaranteed internet access. Any future dependency on a chart library, font, or icon set must be vendored into `app/static/`, not linked from a CDN.

## Maintaining this file

Keep this file for knowledge useful to almost every future agent session in this project.
Do not repeat what the codebase already shows; point to the authoritative file or command instead.
Prefer rewriting or pruning existing entries over appending new ones.
When updating this file, preserve this bar for all agents and keep entries concise.
