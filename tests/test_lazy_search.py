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
    db.session.add_all(
        PurchaseLot(name="Lot %d" % n, date=datetime.date.today(), price=1)
        for n in (1, 2)
    )
    db.session.commit()

    html = client.get("/unitmodelview/searchoptions/purchase_lot/").get_data(
        as_text=True
    )

    assert html.startswith("<select")
    assert "Lot 1" in html and "Lot 2" in html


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


# --- Search dropdowns that are typed into (big tables) ---------------------


def _artists(n):
    from fbc.models.discogs import Artist

    db.session.add_all(
        Artist(artist_id=i, name="Artist %03d" % i, sort_name="Sort %03d" % i)
        for i in range(1, n + 1)
    )
    db.session.commit()


def _search(client, column, view="unitmodelview", **args):
    response = client.get("/%s/searchoptions/%s/" % (view, column), query_string=args)
    assert response.status_code == 200
    return response.get_json()


def test_a_big_table_dropdown_is_a_remote_one_and_a_small_one_is_still_lazy(client):
    html = client.get("/unitmodelview/list/").get_data(as_text=True)

    for column in ("artist", "discogs_release", "ebay_listing"):
        assert (
            'data-remote-options=\\"/unitmodelview/searchoptions/%s/' % column in html
        )
    assert 'data-lazy-options=\\"/unitmodelview/searchoptions/purchase_lot/' in html
    assert (
        'data-remote-options=\\"/unitmodelview/searchoptions/purchase_lot/' not in html
    )


def test_the_first_page_is_fifty_results_and_more_follow(client):
    _artists(120)

    first = _search(client, "artist")
    second = _search(client, "artist", page=2)
    third = _search(client, "artist", page=3)

    assert [r["text"] for r in first["results"]][:2] == ["No Artist", "Sort 001"]
    assert len(first["results"]) == 50 and first["pagination"] == {"more": True}
    assert len(second["results"]) == 50 and second["pagination"] == {"more": True}
    # No Artist and 120 Artists, 50 a page.
    assert len(third["results"]) == 21 and third["pagination"] == {"more": False}
    ids = [r["id"] for page in (first, second, third) for r in page["results"]]
    assert len(set(ids)) == 121


def test_typing_matches_a_substring_of_the_label_ignoring_case(client):
    _artists(30)

    found = _search(client, "artist", q="SORT 02")

    assert sorted(r["text"] for r in found["results"]) == [
        "Sort 020",
        "Sort 021",
        "Sort 022",
        "Sort 023",
        "Sort 024",
        "Sort 025",
        "Sort 026",
        "Sort 027",
        "Sort 028",
        "Sort 029",
    ]
    assert _search(client, "artist", q="zzz") == {
        "results": [],
        "pagination": {"more": False},
    }


def test_the_labels_and_order_are_the_dropdowns_own(client):
    from fbc.models.discogs import Artist

    db.session.add_all(
        [
            Artist(artist_id=1, name="Zed", sort_name="Beta"),
            Artist(artist_id=2, name="Alpha", sort_name=None),
            Artist(artist_id=3, name="Gamma", sort_name="gamma"),
        ]
    )
    db.session.commit()

    texts = [r["text"] for r in _search(client, "artist")["results"]]

    assert texts == ["No Artist", "Alpha", "Beta", "gamma"]


def test_no_artist_stays_first_and_is_found_by_typing(client):
    _artists(3)

    assert _search(client, "artist")["results"][0] == {
        "id": "none",
        "text": "No Artist",
    }
    assert _search(client, "artist", q="no art")["results"] == [
        {"id": "none", "text": "No Artist"}
    ]


def test_the_blank_choice_of_a_single_select_stays_first(client):
    db.session.add_all([_listing(1), _listing(2)])
    db.session.commit()

    results = _search(client, "ebay_listing")["results"]

    assert results[0] == {"id": "__None", "text": ""}
    assert [r["text"] for r in results[1:]] == [
        "1: Listing number 1 $5.00",
        "2: Listing number 2 $5.00",
    ]
    assert [
        r["id"] for r in _search(client, "ebay_listing", q="number 2")["results"]
    ] == ["2"]


def test_a_many_valued_column_is_a_multiple_select_that_is_typed_into(client):
    from fbc.models.discogs import Genre

    db.session.add_all([Genre(name="Jazz"), Genre(name="Rock")])
    db.session.commit()

    html = client.get("/discogsreleasemodelview/list/").get_data(as_text=True)
    found = _search(client, "genres", view="discogsreleasemodelview", q="ja")

    assert re.search(
        r'multiple=\\"true\\" data-remote-options=\\"/discogsreleasemodelview/'
        r"searchoptions/genres/",
        html,
    )
    assert [r["text"] for r in found["results"]] == ["Jazz"]


def test_the_labels_of_chosen_values_are_asked_for_by_id(client):
    _artists(3)

    found = client.get(
        "/unitmodelview/searchoptions/artist/?ids=2&ids=none&ids=999"
    ).get_json()

    assert found["results"] == [
        {"id": "2", "text": "Sort 002"},
        {"id": "none", "text": "No Artist"},
    ]


def test_an_applied_filter_is_on_the_page_as_a_remote_select_with_its_value(client):
    _artists(3)

    html = client.get("/unitmodelview/list/?_flt_0_artist=2").get_data(as_text=True)

    assert 'option value=\\"2\\" selected' in html
    assert "data-remote-options" in html


def test_the_options_are_kept_for_a_minute_then_read_again(client, monkeypatch):
    import fbc.core.forms as forms

    _artists(2)
    now = [1000.0]
    monkeypatch.setattr(forms.time, "monotonic", lambda: now[0])
    _search(client, "artist")
    from fbc.models.discogs import Artist

    db.session.add(Artist(artist_id=9, name="Late", sort_name="Late"))
    db.session.commit()

    now[0] += 30
    assert "Late" not in [r["text"] for r in _search(client, "artist")["results"]]
    # Typing doesn't read the table again.
    _, statements = _statements(client, "/unitmodelview/searchoptions/artist/?q=sort")
    assert not [s for s in statements if "FROM artist" in s]

    now[0] += 31
    assert "Late" in [r["text"] for r in _search(client, "artist")["results"]]


def test_a_chosen_value_added_since_the_options_were_kept_still_gets_its_label(client):
    _artists(2)
    _search(client, "artist")
    from fbc.models.discogs import Artist

    db.session.add(Artist(artist_id=9, name="Late", sort_name="Late"))
    db.session.commit()

    found = client.get("/unitmodelview/searchoptions/artist/?ids=9").get_json()

    assert found["results"] == [{"id": "9", "text": "Late"}]


def test_the_endpoint_needs_the_list_permission_and_404s_other_columns(client):
    view = next(
        v for v in fbc.appbuilder.baseviews if type(v).__name__ == "UnitModelView"
    )
    assert view.searchoptions.__func__._permission_name == "list"
    assert client.get("/unitmodelview/searchoptions/name/").status_code == 404
    assert client.get("/unitmodelview/searchoptions/nothing/").status_code == 404


def test_a_small_lazy_column_still_gets_the_html_select(client):
    db.session.add(PurchaseLot(name="Big lot", date=datetime.date.today(), price=1))
    db.session.commit()

    response = client.get("/unitmodelview/searchoptions/purchase_lot/")

    assert response.get_data(as_text=True).startswith("<select")


def test_every_remote_column_is_a_lazy_one():
    for view in fbc.appbuilder.baseviews:
        if hasattr(view, "search_remote_columns"):
            assert set(view.search_remote_columns) <= set(view.lazy_search_columns()), (
                type(view).__name__
            )


def test_the_script_turns_remote_selects_into_ajax_select2_boxes():
    from pathlib import Path

    js = (Path(fbc.__file__).parent / "static/js/lazy-search.js").read_text()
    assert "remoteOptions" in js and "ajax" in js and "delay: 250" in js
    assert "ids=" in js and 'select2("destroy")' in js
