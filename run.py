"""Run Linnie Finances in your browser: `python run.py`, then open
http://127.0.0.1:5050.

Works on macOS, Windows and Linux. On a Mac, `python desktop.py` opens a
native window with a file picker instead.

Set LINNIE_FINANCES_DEBUG=1 for Flask's reloader and debugger. It is off by
default because the debugger can run code, and this app shows your spending.
Port 5050 rather than Flask's usual 5000, which AirPlay uses on macOS.
"""

import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5050")),
        debug=os.environ.get("LINNIE_FINANCES_DEBUG") == "1",
    )
