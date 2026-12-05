"""
Shared pytest fixtures for the fbc test suite.

The real app (fbc/__init__.py) builds its Flask/SQLAlchemy/AppBuilder stack at
*import time*, reading connection settings from the top-level ``config``
module -- which points at a real MySQL server with real credentials. To keep
the test suite hermetic and runnable offline, we install an in-memory SQLite
stand-in for ``config`` in ``sys.modules`` *before* ``fbc`` is ever imported,
so ``app.config.from_object("config")`` picks up the fake module instead of
reading config.py.
"""

import importlib
import logging
import os
import sys
import types

import pytest


def _install_fake_config():
    from flask_appbuilder.security.manager import AUTH_DB

    config = types.ModuleType("config")
    config.SECRET_KEY = "test-secret-key"
    config.SQLALCHEMY_DATABASE_URI = "sqlite://"
    config.SQLALCHEMY_TRACK_MODIFICATIONS = False
    config.CSRF_ENABLED = False
    config.WTF_CSRF_ENABLED = False
    config.APP_NAME = "FBC-Test"
    config.AUTH_TYPE = AUTH_DB
    config.AUTH_USER_REGISTRATION = False
    config.EBAY_SETTINGS = {
        "APP_ID": "test-app-id",
        "DEV_ID": "test-dev-id",
        "CERT_ID": "test-cert-id",
    }
    config.DISCOGS_SETTINGS = {
        "USER_TOKEN": "test-discogs-token",
        "USER_AGENT": "fbc-tests/1.0",
    }
    sys.modules["config"] = config


# Keep AppBuilder's permission-registration logging out of the test output.
logging.getLogger().setLevel(logging.ERROR)

_install_fake_config()
# The suite runs outside dev mode (fbc/core/devmode.py) even when a developer's
# shell turns it on; its tests turn it on themselves. Nor does a shell's
# FBC_CONFIG_* override (fbc/core/settings.py) reach the fake config.
os.environ.pop("FBC_DEV_MODE", None)
for _name in [n for n in os.environ if n.startswith("FBC_CONFIG_")]:
    del os.environ[_name]

# A plain `import fbc` statement here must come after the fake config is
# installed above, which a linter would flag as an out-of-order import
# (E402); importlib.import_module is a regular call, so it doesn't.
fbc = importlib.import_module("fbc")


# Registering every view's permissions (`appbuilder.add_permissions`) takes most
# of a second and a test that signs in does it each time, against a database
# that is rebuilt for each test. So it runs for real once per process; after
# that the rows it made are put back directly.
_PERMISSION_TABLES = (
    "ab_permission",
    "ab_view_menu",
    "ab_role",
    "ab_permission_view",
    "ab_permission_view_role",
)
_permission_rows = None


def _cached_add_permissions(real):
    def add_permissions(*args, **kwargs):
        global _permission_rows
        tables = [fbc.db.metadata.tables[name] for name in _PERMISSION_TABLES]
        if _permission_rows is None:
            real(*args, **kwargs)
            with fbc.db.engine.connect() as connection:
                _permission_rows = {
                    t.name: [
                        dict(row._mapping) for row in connection.execute(t.select())
                    ]
                    for t in tables
                }
            return
        with fbc.db.engine.begin() as connection:
            # Children first on the way out, parents first on the way in.
            for table in reversed(tables):
                connection.execute(table.delete())
            for table in tables:
                if _permission_rows[table.name]:
                    connection.execute(table.insert(), _permission_rows[table.name])
        fbc.db.session.expire_all()

    return add_permissions


fbc.appbuilder.add_permissions = _cached_add_permissions(fbc.appbuilder.add_permissions)


@pytest.fixture
def app():
    """The single, module-level Flask application under test."""
    return fbc.app


@pytest.fixture
def db():
    """The single, module-level Flask-SQLAlchemy extension under test."""
    return fbc.db


@pytest.fixture(autouse=True)
def fresh_search_options():
    """The search dropdowns keep their options for a minute; not across tests."""
    from fbc.core.forms import clear_search_options_cache

    clear_search_options_cache()
    yield


@pytest.fixture(autouse=True)
def app_context():
    """
    Give every test an application/request context (so things like
    ``url_for`` work) and a clean, isolated database.
    """
    with fbc.app.test_request_context():
        fbc.db.session.remove()
        fbc.db.drop_all()
        fbc.db.create_all()
        try:
            yield fbc.app
        finally:
            fbc.db.session.remove()


@pytest.fixture(autouse=True)
def sync_job_folder(tmp_path, monkeypatch):
    """Keep each test's background sync jobs (fbc/state.py) out of /tmp."""
    folder = tmp_path / "sync-jobs"
    monkeypatch.setitem(fbc.app.config, "SYNC_JOB_FOLDER", str(folder))
    return folder


@pytest.fixture(autouse=True)
def pictures_folder(tmp_path, monkeypatch):
    """Keep each test's stored pictures (fbc/pictures/store.py) out of the repo."""
    folder = tmp_path / "pictures"
    monkeypatch.setitem(fbc.app.config, "PICTURES_DIR", str(folder))
    return folder


@pytest.fixture
def inline_sync(monkeypatch):
    """Run background sync jobs in the test's own thread, before start() returns."""
    from fbc.sync import state

    monkeypatch.setattr(state, "_spawn", lambda target: target())
