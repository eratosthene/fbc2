"""The installable shell (#303): the manifest, the service worker, the offline
page and the version on static files. Install and update behaviour is checked
on a phone."""

import json
import re

import pytest
from auth import signed_in_client

import fbc
from fbc.core import pwa


@pytest.fixture
def client(app):
    return app.test_client()


def test_the_manifest_needs_no_sign_in_and_says_what_to_install(client):
    response = client.get("/manifest.webmanifest")

    assert response.status_code == 200
    assert response.mimetype == "application/manifest+json"
    assert response.headers["Cache-Control"] == "no-cache"
    manifest = json.loads(response.get_data(as_text=True))
    assert manifest["name"] == manifest["short_name"] == "FBC"
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == "/"
    assert manifest["theme_color"] == manifest["background_color"] == "#060606"


def test_the_manifests_icons_exist_and_include_a_maskable_one(client):
    manifest = client.get("/manifest.webmanifest").get_json(force=True)

    sizes = {(i["sizes"], i["purpose"]) for i in manifest["icons"]}
    assert ("192x192", "any") in sizes
    assert ("512x512", "any") in sizes
    assert ("512x512", "maskable") in sizes
    for icon in manifest["icons"]:
        src = icon["src"].split("?")[0]
        assert src.startswith("/static/img/")
        assert client.get(icon["src"]).status_code == 200
        assert client.get(icon["src"]).mimetype == "image/png"


def test_a_dev_copy_is_named_so_on_the_home_screen(app, client):
    app.config["DEV_MODE"] = True
    try:
        manifest = client.get("/manifest.webmanifest").get_json(force=True)
    finally:
        app.config["DEV_MODE"] = False

    assert manifest["name"] == "FBC dev"


def test_the_service_worker_is_at_the_root_and_never_cached(client):
    response = client.get("/service-worker.js")

    assert response.status_code == 200
    assert response.mimetype == "text/javascript"
    assert response.headers["Cache-Control"] == "no-cache"


def test_the_worker_is_named_for_the_deploy(client, monkeypatch):
    monkeypatch.setenv("FBC_REVISION", "sha-1a2b3c4")

    body = client.get("/service-worker.js").get_data(as_text=True)

    assert 'const REVISION = "sha-1a2b3c4";' in body
    assert "const DEPLOY = true;" in body


def test_a_local_run_is_not_a_deploy(client, monkeypatch):
    monkeypatch.delenv("FBC_REVISION", raising=False)

    body = client.get("/service-worker.js").get_data(as_text=True)

    assert re.search(r'const REVISION = "dev-\d+";', body)
    assert "const DEPLOY = false;" in body


def test_the_worker_waits_for_the_page_before_taking_over(client):
    body = client.get("/service-worker.js").get_data(as_text=True)

    # skipWaiting only in answer to the page's message, never on install.
    assert body.count("skipWaiting()") == 1
    assert body.index('"skip-waiting"') < body.index("skipWaiting()")


def test_the_worker_only_keeps_static_files_and_the_offline_page(client):
    body = client.get("/service-worker.js").get_data(as_text=True)

    assert '"/static/"' in body and '"/appbuilder/static/"' in body
    # Pages are fetched, never put in a cache.
    navigate = body[body.index('request.mode === "navigate"') :]
    assert "remember(" not in navigate
    assert "OFFLINE" in navigate


def test_the_offline_page_is_plain_and_needs_no_sign_in(client):
    response = client.get("/offline")

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "You're offline" in page
    assert "<link" not in page and "<script src" not in page


def test_static_files_carry_the_deploy_id(app, monkeypatch):
    monkeypatch.setenv("FBC_REVISION", "sha-1a2b3c4")
    with app.test_request_context():
        from flask import url_for

        assert url_for("static", filename="css/fbc.css").endswith("?v=sha-1a2b3c4")
        assert url_for("appbuilder.static", filename="css/ab.css").endswith(
            "?v=sha-1a2b3c4"
        )
        # An explicit version isn't replaced.
        assert "v=7" in url_for("static", filename="css/fbc.css", v=7)


def test_a_versioned_static_file_is_still_served(client, monkeypatch):
    monkeypatch.setenv("FBC_REVISION", "sha-1a2b3c4")

    assert client.get("/static/css/fbc.css?v=sha-1a2b3c4").status_code == 200


def test_every_page_links_the_manifest_icons_and_worker(app):
    page = signed_in_client(app).get("/").get_data(as_text=True)

    assert 'rel="manifest" href="/manifest.webmanifest"' in page
    assert 'name="theme-color" content="#060606"' in page
    assert 'rel="apple-touch-icon"' in page
    assert 'name="apple-mobile-web-app-capable" content="yes"' in page
    assert "js/pwa.js" in page


def test_the_login_page_links_them_too(client):
    page = client.get("/login/").get_data(as_text=True)

    assert 'rel="manifest"' in page
    assert "js/pwa.js" in page


def test_revision_without_a_deploy_id_is_stable_within_a_run(monkeypatch):
    monkeypatch.delenv("FBC_REVISION", raising=False)

    assert pwa.revision() == pwa.revision()
    assert pwa.revision().startswith("dev-")
    assert not pwa.is_deploy()


def test_the_app_has_the_routes(app):
    rules = {rule.rule for rule in fbc.app.url_map.iter_rules()}

    assert {"/manifest.webmanifest", "/service-worker.js", "/offline"} <= rules


def test_the_update_bar_makes_room_for_itself():
    # It is fixed to the bottom, so it hid the footer and the Ship bar (#314).
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "fbc/static"
    js = (root / "js/pwa.js").read_text()
    css = (root / "css/fbc.css").read_text()

    assert 'classList.add("fbc-update-shown")' in js
    assert "html.fbc-update-shown body { padding-bottom:" in css
    assert "html.fbc-update-shown .ship-actions { bottom:" in css
