"""The search form's dropdowns load when their filter is added, not with the page."""

import datetime
import re

import pytest
from auth import signed_in_client
from sqlalchemy import event
from sqlalchemy.engine import Engine

import fbc
from fbc import db
from fbc.models.ebay import EbayListing
from fbc.models.inventory import PurchaseLot, StorageBox, Unit


@pytest.fixture
def client(app):
    return signed_in_client(app)


def _statements(client, path):
    seen = []

    def record(conn, cursor, statement, *args):
        seen.append(statement)

    event.listen(Engine, "before_cursor_execute", record)
    try:
        response = client.get(path)
    finally:
        event.remove(Engine, "before_cursor_execute", record)
    return response, seen


def _listing(n):
    return EbayListing(
        item_id=str(n),
        title="Listing number %d" % n,
        price=5.0,
        url="https://example.com/%d" % n,
    )


def test_the_page_leaves_out_the_options_and_the_url_is_there_to_load_them(client):
    db.session.add_all([_listing(1), _listing(2)])
    db.session.commit()

    response, statements = _statements(client, "/unitmodelview/list/")
    html = response.get_data(as_text=True)

    assert "Listing number 1" not in html
    assert "data-lazy-options" in html
    assert "/unitmodelview/searchoptions/ebay_listing/" in html
    assert "js/lazy-search.js" in html
    # Nothing read the listings table just to draw the form.
    assert not [s for s in statements if "FROM ebay_listing" in s]


def test_the_options_url_returns_every_option(client):
    db.session.add_all([_listing(1), _listing(2)])
    db.session.commit()

    html = client.get("/unitmodelview/searchoptions/ebay_listing/").get_data(
        as_text=True
    )

    assert html.startswith("<select")
    assert "Listing number 1" in html and "Listing number 2" in html


def test_a_column_that_is_not_lazy_has_no_options_url(client):
    assert client.get("/unitmodelview/searchoptions/name/").status_code == 404
    assert client.get("/unitmodelview/searchoptions/nothing/").status_code == 404


def test_a_filter_already_applied_keeps_its_choice_on_the_page(client):
    db.session.add(PurchaseLot(name="Big lot", date=datetime.date.today(), price=1))
    db.session.commit()
    lot_id = db.session.query(PurchaseLot).one().id

    html = client.get("/unitmodelview/list/?_flt_0_purchase_lot=%d" % lot_id).get_data(
        as_text=True
    )

    # The form's HTML is embedded as JSON, which escapes its quotes and angle
    # brackets.
    assert 'option value=\\"%d\\" selected' % lot_id in html


def test_every_dropdown_that_lists_a_table_is_lazy():
    from flask_appbuilder.fields import QuerySelectField, QuerySelectMultipleField

    for view in fbc.appbuilder.baseviews:
        if not hasattr(view, "lazy_search_columns"):
            continue
        lazy = set(view.lazy_search_columns())
        for column in view.search_columns:
            field = getattr(view.search_form, column).field_class
            if issubclass(field, (QuerySelectField, QuerySelectMultipleField)):
                assert column in lazy, (type(view).__name__, column)


def test_the_script_waits_for_the_filter_row_and_keeps_the_selection():
    from pathlib import Path

    js = (Path(fbc.__file__).parent / "static/js/lazy-search.js").read_text()
    assert "MutationObserver" in js
    assert "lazyOptions" in js and "selectedOptions" in js


def test_a_page_of_units_loads_their_lots_boxes_and_listings_in_one_query_each(client):
    for n in range(6):
        lot = PurchaseLot(name="Lot %d" % n, date=datetime.date.today(), price=1)
        box = StorageBox(name="Box %d" % n)
        listing = _listing(n)
        db.session.add_all([lot, box, listing])
        db.session.flush()
        db.session.add(
            Unit(
                name="Unit %d" % n,
                unit_type='12" LP',
                pressing="",
                purchase_lot_id=lot.id,
                storage_box_id=box.id,
                ebay_listing_id=listing.item_id,
                sold=False,
            )
        )
    db.session.commit()
    db.session.expire_all()

    response, statements = _statements(client, "/unitmodelview/list/")

    html = response.get_data(as_text=True)
    assert "Lot 5" in html and "Box 5" in html and "Listing number 5" not in html
    # A lazy load by row is "WHERE table.id = ?"; the page's own is "IN (...)".
    for table in ("purchase_lot", "storage_box", "ebay_listing"):
        one_by_one = [
            s for s in statements if "FROM " + table in s and re.search(r"= \?\s*$", s)
        ]
        assert not one_by_one, (table, len(one_by_one))
        assert [s for s in statements if "FROM " + table in s and " IN (" in s]
