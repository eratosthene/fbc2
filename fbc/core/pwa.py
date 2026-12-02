"""
What makes the site installable on a phone (#303): a web app manifest, a
service worker, an offline page, and a version on every static file.

The routes are plain Flask routes, not Flask-AppBuilder views, so they need no
sign-in: a browser fetches the manifest and the worker without cookies. They
hold nothing from the database.

The version is the deploy id (FBC_REVISION, which CI builds into the image).
A new deploy gives new static URLs (?v=<id>) and a new worker cache, so a
phone can't mix old and new files. A local run has no deploy id and uses the
time it started, and its worker fetches static files from the network first,
so development always shows the files on disk.

Imports nothing from the other areas, like devmode.py.
"""

import os
import time

from flask import Response, jsonify, render_template, url_for

# Cyborg, the theme (APP_THEME in config.py), paints the page this colour.
THEME_COLOR = "#060606"

_started = str(int(time.time()))


def revision():
    """The deploy id, or `dev-` and the time this run started."""
    return os.environ.get("FBC_REVISION", "").strip() or "dev-" + _started


def is_deploy():
    return bool(os.environ.get("FBC_REVISION", "").strip())


def init_app(app):
    @app.url_defaults
    def version_static(endpoint, values):
        # Ours (static) and Flask-AppBuilder's (appbuilder.static). The query
        # changes with each deploy, so a cached copy is never the wrong one.
        if endpoint.endswith("static") and "v" not in values:
            values["v"] = revision()

    @app.context_processor
    def pwa_context():
        return {"theme_color": THEME_COLOR}

    @app.route("/manifest.webmanifest")
    def pwa_manifest():
        dev = bool(app.config.get("DEV_MODE"))
        # The home screen label; a dev copy says so, since its data is fake.
        name = "FBC dev" if dev else "FBC"

        def icon(file, size, purpose="any"):
            return {
                "src": url_for("static", filename="img/" + file),
                "sizes": "%dx%d" % (size, size),
                "type": "image/png",
                "purpose": purpose,
            }

        response = jsonify(
            name=name,
            short_name=name,
            start_url="/",
            scope="/",
            display="standalone",
            theme_color=THEME_COLOR,
            background_color=THEME_COLOR,
            icons=[
                icon("icon-192.png", 192),
                icon("icon-512.png", 512),
                icon("icon-maskable-512.png", 512, "maskable"),
            ],
        )
        response.mimetype = "application/manifest+json"
        response.headers["Cache-Control"] = "no-cache"
        return response

    @app.route("/service-worker.js")
    def pwa_service_worker():
        # At the root, so its scope is the whole site; under /static/ it could
        # only control /static/. no-cache so a browser checks for a new one
        # every time, which is how an update is noticed.
        response = Response(
            render_template(
                "pwa/service-worker.js", revision=revision(), deploy=is_deploy()
            ),
            mimetype="text/javascript",
        )
        response.headers["Cache-Control"] = "no-cache"
        return response

    @app.route("/offline")
    def pwa_offline():
        # What the worker shows when a page can't be reached. Plain, with no
        # files of its own, so it works with nothing else cached.
        return render_template("pwa/offline.html", theme_color=THEME_COLOR)
