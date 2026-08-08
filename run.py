"""Local dev entry point: `python run.py` starts Linnie Finances on
http://127.0.0.1:5000, in a normal browser tab (not a native window).

For the real packaged experience, use `desktop.py` (or the built `.app` -
see README.md) instead. This is only for iterating on the Flask/HTML/JS
without rebuilding the app bundle each time; the native file-picker on
the setup screen isn't available here (see `app/static/setup.js`'s
dev-mode fallback).
"""

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
