"""Native macOS app entry point.

Starts the Flask app (from `app.create_app()`) on a background thread
bound to `127.0.0.1` only (never `0.0.0.0` - this is a single-user local
app, not a service, and the dev server should never be reachable from
the network), then opens a real Cocoa/WKWebView window via `pywebview`
pointed at it - a native window, not a browser tab, per
`data/finances-macos-app-research/report.md`.

This is the script PyInstaller packages (`pyinstaller --windowed
desktop.py`, see `packaging/build_app.sh`). `run.py` is the separate,
plain-Flask dev entry point (browser, not a native window) used for local
development/testing without needing to rebuild the `.app`.
"""

from __future__ import annotations

import socket
import threading
import time

import webview

from app import create_app


class Api:
    """Bridged to the page as `window.pywebview.api` (see
    `app/static/setup.js`). Only exposes what a web page fundamentally
    cannot do itself: opening a native "choose a file" dialog. Everything
    else (persisting the chosen path, reading/aggregating the workbook)
    goes through the normal Flask HTTP API so it stays testable without a
    real window.
    """

    def __init__(self) -> None:
        self.window: webview.Window | None = None

    def choose_numbers_file(self):
        if self.window is None:
            return None
        file_types = ("Numbers or Excel files (*.numbers;*.xlsx)", "All files (*.*)")
        result = self.window.create_file_dialog(
            webview.FileDialog.OPEN, allow_multiple=False, file_types=file_types
        )
        if not result:
            return None
        return result[0] if isinstance(result, (list, tuple)) else result


def _free_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def _wait_for_server(port: int, timeout: float = 20.0, interval: float = 0.5) -> None:
    """Block (on the main thread, before `webview.start()` has begun
    pumping the app's run loop) until the background Flask thread is
    accepting connections.

    A short grace sleep before the first attempt, then a handful of
    widely-spaced retries, bounded by `timeout`. Flask/Werkzeug startup
    is fast in practice (well under a second, packaged or not - measured
    hands-on during v1 development), so this is mostly a safety margin
    for a slow cold start on an underpowered Mac, not a routine wait.

    Sharp edge found and fixed during v1 development, worth knowing if
    this ever seems to hang again while iterating on packaging: repeatedly
    rebuilding and relaunching a `.app` under the *same* bundle identifier
    can leave stale/corrupted state in `~/Library/WebKit/<bundle-id>/`
    (pywebview's WKWebView per-bundle-ID persistent storage), which made
    every subsequent launch hang indefinitely until that directory was
    removed - a local dev-machine artifact, not a code defect, and not
    something a real first-time install of the built `.app` would ever
    hit. If a rebuilt dev `.app` ever hangs on launch again, try `rm -rf
    ~/Library/WebKit/com.linniefinances.app` before assuming it's this
    function's fault.
    """
    time.sleep(1.5)
    deadline = time.time() + timeout
    while True:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(2.0)
                sock.connect(("127.0.0.1", port))
            return
        except OSError:
            if time.time() >= deadline:
                raise RuntimeError("Local server did not start in time.")
            time.sleep(interval)


def main() -> None:
    flask_app = create_app()
    port = _free_port()

    def _run_server() -> None:
        try:
            flask_app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)
        except Exception:
            import traceback

            traceback.print_exc()

    server_thread = threading.Thread(target=_run_server, daemon=True)
    server_thread.start()
    _wait_for_server(port)

    api = Api()
    window = webview.create_window(
        "Linnie Finances",
        f"http://127.0.0.1:{port}/",
        js_api=api,
        width=1120,
        height=800,
        min_size=(860, 600),
        background_color="#faf6f0",
    )
    api.window = window
    webview.start()


if __name__ == "__main__":
    main()
