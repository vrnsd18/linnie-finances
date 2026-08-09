"""Flask app factory for Linnie Finances.

Single-user, local-only: no auth, no database, no network calls. The
`.numbers`/`.xlsx` file itself is the source of truth (read via
`app/cache.py`'s mtime-gated cache); the only thing persisted by this app
is the small local-preferences file described in `app/config.py`.
"""

from flask import Flask


def create_app() -> Flask:
    app = Flask(__name__)

    from . import routes

    routes.register(app)

    return app
