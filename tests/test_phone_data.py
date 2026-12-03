"""What a phone keeps (#304): a 30-day sign-in, and a list of what the browser
saves, so a new feature can't start saving something without it being noticed."""

import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from auth import signed_in_client


ROOT = Path(__file__).resolve().parent.parent


def _expires(response):
    for header in response.headers.getlist("Set-Cookie"):
        if header.startswith("session="):
            found = re.search(r"Expires=([^;]+)", header)
            return parsedate_to_datetime(found.group(1)) if found else None
    return "no cookie"


def _days_left(response):
    expires = _expires(response)
    assert isinstance(expires, datetime), expires
    return (expires - datetime.now(timezone.utc)).total_seconds() / 86400


def test_a_signed_in_phone_stays_signed_in_for_30_days_by_default(app):
    assert app.config["PERMANENT_SESSION_LIFETIME"] == timedelta(days=30)
    client = signed_in_client(app)

    assert 29.9 < _days_left(client.get("/")) < 30.1


def test_the_session_follows_the_setting(app, monkeypatch):
    monkeypatch.setitem(app.config, "PERMANENT_SESSION_LIFETIME", timedelta(days=7))
    client = signed_in_client(app)

    assert 6.9 < _days_left(client.get("/")) < 7.1


def test_a_static_file_does_not_start_a_session_for_a_stranger(app):
    response = app.test_client().get("/static/css/fbc.css")

    assert _expires(response) == "no cookie"


def test_the_template_lets_a_setting_change_it():
    template = (ROOT / "config.py.tpl").read_text()
    assert "PERMANENT_SESSION_LIFETIME" in template and "timedelta(days=30)" in template


# What may be saved on a phone is only what a tag or a table sign shows: Unit id,
# artist, title, pressing, grades, Storage Box and Retail Price, plus queued
# sales. Never a cost, a purchase price, a buyer, a receipt or anything from eBay
# or Discogs. Every file that uses the browser's storage is named here, with
# what it saves; a new one fails this test until it is added after reading
# "What a phone keeps" in docs/development.md.
STORAGE_USERS = {
    "fbc/static/js/pos.js": "the Point of Sale cart (fbc-pos-cart): Units and prices",
    "fbc/static/js/list-columns.js": "the Columns choice for a list: a preference",
    "fbc/templates/ebay_draft/_preview.html": "the preview's window height: a preference",
    "fbc/static/js/phone-data.js": "clears the saved data on sign-out",
}
STORAGE = re.compile(r"localStorage|sessionStorage|indexedDB|caches\.open")


def _files_using_storage():
    found = set()
    for folder in ("fbc/static/js", "fbc/templates"):
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in (".js", ".html"):
                if STORAGE.search(path.read_text()):
                    found.add(str(path.relative_to(ROOT)))
    return found


def test_only_known_files_save_things_on_the_phone():
    # The service worker's caches are for the shell and hold no data.
    found = _files_using_storage() - {"fbc/templates/pwa/service-worker.js"}
    assert found == set(STORAGE_USERS), (
        "A file saves data in the browser. Read 'What a phone keeps' in "
        "docs/development.md, keep it to what a tag shows, use the fbc-data- "
        "names so signing out clears it, and add it to STORAGE_USERS: "
        + ", ".join(sorted(found ^ set(STORAGE_USERS)))
    )


def test_the_cart_key_is_one_sign_out_clears():
    script = (ROOT / "fbc/static/js/phone-data.js").read_text()
    pos = (ROOT / "fbc/static/js/pos.js").read_text()
    key = re.search(r'KEY = "([^"]+)"', pos).group(1)
    pattern = re.search(r"var KEY = /\^\(([^)]*)\)/", script).group(1)
    assert any(key.startswith(prefix) for prefix in pattern.split("|"))


def test_every_page_loads_the_sign_out_script(app):
    html = signed_in_client(app).get("/").get_data(as_text=True)
    assert "js/phone-data.js" in html
