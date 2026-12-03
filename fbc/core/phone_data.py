"""
What a phone keeps (#304): how long it stays signed in. What the browser saves
on it, and clearing that on sign-out, is static/js/phone-data.js.

A signed-in phone stays signed in for PERMANENT_SESSION_LIFETIME (30 days
unless config.py says otherwise), counted from its last visit, instead of until
the browser or app is closed. The phone's own screen lock is the protection.
"""

from datetime import timedelta

from flask import request, session

DEFAULT_LIFETIME = timedelta(days=30)


def init_app(app):
    # Flask's own default is 31 days. Set before config.py is read (see
    # fbc/__init__.py), so a setting there or in the environment wins.
    app.config["PERMANENT_SESSION_LIFETIME"] = DEFAULT_LIFETIME

    @app.before_request
    def keep_signed_in():
        # Not for static files: they need no session, so a visitor with no
        # cookie isn't given one just for asking for a stylesheet.
        if request.endpoint != "static":
            session.permanent = True
