"""Feedback for a tap (#314): the busy bar, the double-press guard and the
press effect. They are a script and a stylesheet, so these read the files; how
they look and feel needs a browser."""

from pathlib import Path

from auth import signed_in_client

ROOT = Path(__file__).resolve().parent.parent / "fbc"
JS = (ROOT / "static/js/busy.js").read_text()
CSS = (ROOT / "static/css/fbc.css").read_text()


def test_every_page_loads_the_script(app):
    html = signed_in_client(app).get("/").get_data(as_text=True)

    assert "js/busy.js" in html


def test_a_second_press_is_ignored_without_disabling_the_button():
    # A disabled button leaves its name and value out of the form, and Ship
    # This tells its Update, Re-roll and Ship buttons apart by them.
    assert "data-fbc-sent" in JS and "preventDefault" in JS
    assert ".disabled" not in JS and "disabled =" not in JS


def test_it_leaves_alone_what_does_not_replace_the_page():
    for rule in ("download", "data-no-busy", "_self", "origin", "defaultPrevented"):
        assert rule in JS
    # A back button can show a page from memory that was left busy.
    assert '"pageshow"' in JS and "SAFETY_MS" in JS


def test_a_bare_hash_link_is_not_a_page_change():
    # Add Filter in a search is <a href="#">: its .hash is empty, so it was
    # taken for a link to another page and dimmed the screen for the whole
    # safety wait (15 s). The href attribute is what says it stays here.
    assert 'getAttribute("href")' in JS and 'charAt(0) === "#"' in JS
    # The check comes before any that start the wait.
    assert JS.index('charAt(0) === "#"') < JS.index("return true;")


def test_the_iphone_gets_its_touch_listener():
    assert '"touchstart"' in JS


def test_downloads_are_marked_so_the_bar_does_not_stick():
    for name in (
        "pictures/show.html",
        "discogs_listing/show.html",
        "reports/_period.html",
    ):
        text = (ROOT / "templates" / name).read_text()
        assert "data-no-busy" in text, name


def test_the_press_effect_and_the_bar_are_styled():
    assert "a:active, .btn:active, button:active" in CSS
    assert "html.fbc-busy::before" in CSS and "@keyframes fbc-busy-bar" in CSS
    assert "prefers-reduced-motion" in CSS
