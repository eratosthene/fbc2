"""Add and Edit forms on a phone: stacked rows, and a number keypad where safe.

The CSS test reads the stylesheet as text; how the form looks needs a browser
at phone width.
"""

import re
from pathlib import Path

import pytest
from auth import signed_in_client

import fbc
from fbc.models.inventory import Unit

CSS = (Path(__file__).resolve().parent.parent / "fbc/static/css/fbc.css").read_text()


@pytest.fixture
def client(app):
    return signed_in_client(app)


def test_form_rows_are_stacked_and_wrap_under_768px():
    block = CSS[CSS.index("Add and Edit forms, on a phone") :]
    assert re.search(
        r"form#model_form table > tbody > tr > td\s*\{[^}]*white-space:\s*normal",
        block,
    )
    assert "display: block" in block
    assert "form#model_form .select2-container" in block


def _unit_edit_html(client):
    unit = Unit(name="U", retail_price=5.0)
    fbc.db.session.add(unit)
    fbc.db.session.commit()
    return client.get("/unitmodelview/edit/%d" % unit.id).get_data(as_text=True)


def _input_tag(html, field_id):
    return re.search(r'<input[^>]*id="%s"[^>]*>' % field_id, html).group(0)


def test_unit_prices_ask_for_a_decimal_keypad(client):
    html = _unit_edit_html(client)
    assert 'inputmode="decimal"' in _input_tag(html, "retail_price")


def test_fields_that_can_be_negative_get_no_keypad_hint(client):
    html = _unit_edit_html(client)
    assert "inputmode" not in _input_tag(html, "name")


def test_a_draft_page_has_buttons_down_to_its_pictures(client):
    from fbc.models.ebay import EbayDraft

    unit = Unit(name="U", unit_type="LP", pressing="1st", retail_price=5.0)
    draft = EbayDraft(unit=unit, title="T", price=5.0, status="draft")
    fbc.db.session.add_all([unit, draft])
    fbc.db.session.commit()

    html = client.get("/ebaydraftmodelview/show/%d" % draft.id).get_data(as_text=True)

    assert 'href="#draft-pictures"' in html
    assert 'id="draft-pictures"' in html
    assert html.index('href="#draft-pictures"') < html.index("How buyers see it")


def _draft_with_pictures(tmp_path, n):
    from fake_pictures import jpeg
    from fbc.models.ebay import EbayDraft
    from fbc.pictures import store

    unit = Unit(name="U", unit_type="LP", pressing="1st", retail_price=5.0)
    draft = EbayDraft(unit=unit, title="T", price=5.0, status="draft")
    fbc.db.session.add_all([unit, draft])
    fbc.db.session.commit()
    for i in range(n):
        store.add(unit, jpeg(), "p%d.jpg" % i)
    fbc.db.session.commit()
    return unit, draft


def test_a_draft_can_delete_all_pictures_after_a_count(client):
    from fbc.pictures import store

    unit, draft = _draft_with_pictures(None, 3)

    html = client.get("/ebaydraftmodelview/show/%d" % draft.id).get_data(as_text=True)
    assert "Delete all 3 pictures of this Unit" in html
    assert "Remove this picture from the Unit" in html

    page = client.post(
        "/ebaydraftmodelview/clearpictures/%d" % draft.id, follow_redirects=True
    )
    assert "Deleted 3 pictures." in page.get_data(as_text=True)
    assert store.for_unit(unit) == []


def test_a_listed_draft_cannot_delete_pictures(client):
    from fbc.pictures import store

    unit, draft = _draft_with_pictures(None, 1)
    draft.status = "listed"
    fbc.db.session.commit()

    html = client.get("/ebaydraftmodelview/show/%d" % draft.id).get_data(as_text=True)
    assert "Delete all pictures" not in html
    response = client.post("/ebaydraftmodelview/clearpictures/%d" % draft.id)
    assert response.status_code == 400
    assert len(store.for_unit(unit)) == 1
