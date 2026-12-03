"""The Units list's search box (#296): its route, and the matching it shares
with the Point of Sale."""

import datetime

import pytest
from auth import signed_in_client

import fbc
from fbc.models.discogs import Artist, DiscogsRelease
from fbc.models.inventory import PurchaseLot, StorageBox, Unit, match_words
from fbc.models.sales import SalesReceipt


@pytest.fixture
def client(app):
    return signed_in_client(app)


_next_release = [5000]


def _unit(name="Unit", artist=None, title=None, box=None, **kwargs):
    unit = Unit(name=name, retail_price=10.0, storage_box=box, **kwargs)
    if artist or title:
        _next_release[0] += 1
        release = DiscogsRelease(release_id=_next_release[0], title=title)
        unit.discogs_release = release
        if artist:
            release.artists = [Artist(artist_id=release.release_id, name=artist)]
    fbc.db.session.add(unit)
    fbc.db.session.commit()
    return unit


def _found(client, **args):
    response = client.get("/unitmodelview/typeahead", query_string=args)
    assert response.status_code == 200
    return response.get_json()["units"]


def test_words_match_artist_and_title_in_any_order(client):
    wanted = _unit(artist="Miles Davis", title="Kind of Blue")
    _unit(artist="Miles Davis", title="Bitches Brew")
    _unit(artist="John Coltrane", title="Blue Train")

    assert [u["id"] for u in _found(client, q="blue miles")] == [wanted.id]
    assert len(_found(client, q="miles")) == 2
    assert [u["id"] for u in _found(client, q="KIND OF")] == [wanted.id]


def test_it_finds_by_the_units_own_name(client):
    unit = _unit(name="Mystery lot find")

    assert [u["id"] for u in _found(client, q="mystery")] == [unit.id]


def test_sold_units_are_found_and_marked(client):
    unit = _unit(artist="Prince", title="Sign o the Times", sold=True)
    receipt = SalesReceipt(date=datetime.date(2026, 12, 1))
    fbc.db.session.add(receipt)
    fbc.db.session.commit()
    on_receipt = _unit(artist="Prince", title="1999", sales_receipt_id=receipt.id)
    open_unit = _unit(artist="Prince", title="Purple Rain")

    by_id = {u["id"]: u for u in _found(client, q="prince")}

    assert by_id[unit.id]["sold"] is True
    assert by_id[on_receipt.id]["sold"] is True
    assert by_id[open_unit.id]["sold"] is False


def test_a_storage_box_narrows_the_search_and_can_stand_alone(client):
    box = StorageBox(name="Jazz 1")
    fbc.db.session.add(box)
    fbc.db.session.commit()
    inside = _unit(artist="Art Blakey", title="Moanin", box=box)
    _unit(artist="Art Blakey", title="Free for All")

    assert [u["id"] for u in _found(client, q="blakey", box=box.id)] == [inside.id]
    assert [u["id"] for u in _found(client, box=box.id)] == [inside.id]


def test_nothing_to_search_for_finds_nothing(client):
    _unit(artist="Prince", title="Purple Rain")

    assert _found(client) == []
    assert _found(client, q="   ") == []
    assert _found(client, box="not-a-number") == []


def test_percent_and_underscore_are_not_wildcards(client):
    _unit(artist="Prince", title="Purple Rain")
    literal = _unit(name="100% pure")

    assert _found(client, q="%") == [
        u for u in _found(client, q="%") if u["id"] == literal.id
    ]
    assert _found(client, q="_") == []


def test_a_result_links_to_the_units_page(client):
    unit = _unit(artist="Prince", title="Purple Rain")

    (card,) = _found(client, q="purple")

    assert card["url"].endswith("/unitmodelview/show/%d" % unit.id)
    assert card["artist"] == "Prince"
    assert card["title"] == "Purple Rain"


def test_a_result_names_its_purchase_lot(client):
    lot = PurchaseLot(name="Estate sale", date=datetime.date(2026, 3, 14), price=50.0)
    fbc.db.session.add(lot)
    fbc.db.session.commit()
    bought = _unit(artist="Prince", title="Purple Rain", purchase_lot=lot)
    _unit(artist="Prince", title="1999")

    by_id = {u["id"]: u for u in _found(client, q="prince")}

    assert by_id[bought.id]["lot"] == "Estate sale"
    assert [u["lot"] for u in by_id.values() if u["id"] != bought.id] == [""]


def test_results_are_limited(client):
    for n in range(25):
        _unit(name="Bulk %02d" % n)

    assert len(_found(client, q="bulk")) == 20


def test_the_search_needs_signing_in(app):
    response = app.test_client().get("/unitmodelview/typeahead?q=x")

    assert response.status_code in (301, 302, 401, 403)


def test_the_list_page_has_the_box_above_the_search_panel(client):
    page = client.get("/unitmodelview/list/").get_data(as_text=True)

    box = page.index('id="typeahead"')
    assert box < page.index("filter_form")
    assert "/unitmodelview/typeahead" in page
    assert "js/typeahead.js" in page


def test_match_words_is_what_the_point_of_sale_uses(app):
    unit = _unit(artist="Prince", title="Purple Rain")
    _unit(artist="Prince", title="1999")

    query = match_words(fbc.db.session.query(Unit), "purple prince")

    assert [u.id for u in query] == [unit.id]


def test_a_result_has_edit_pictures_and_draft_links(client):
    unit = _unit(artist="Prince", title="Purple Rain")

    (card,) = _found(client, q="purple")

    assert card["edit_url"].endswith("/unitmodelview/edit/%d" % unit.id)
    assert card["pictures_url"].endswith("/unitpictures/show/%d" % unit.id)
    assert card["draft_url"].endswith("/ebaydraftmodelview/fromunit/%d" % unit.id)


def test_a_sold_unit_has_no_draft_link(client):
    receipt = SalesReceipt(date=datetime.date(2026, 1, 1))
    fbc.db.session.add(receipt)
    fbc.db.session.commit()
    _unit(artist="Prince", title="Purple Rain", sales_receipt_id=receipt.id)

    (card,) = _found(client, q="purple")

    assert "draft_url" not in card
    assert "edit_url" in card and "pictures_url" in card


def test_a_unit_already_on_ebay_has_no_draft_link(client):
    from fbc.models.ebay import EbayListing

    listing = EbayListing(item_id="990000000009", title="x", price=5.0, url="u")
    fbc.db.session.add(listing)
    fbc.db.session.commit()
    _unit(artist="Prince", title="Purple Rain", ebay_listing_id=listing.item_id)

    (card,) = _found(client, q="purple")

    assert "draft_url" not in card


def test_the_script_makes_buttons_not_a_link_inside_a_link():
    from pathlib import Path

    js = (
        Path(__file__).resolve().parent.parent / "fbc/static/js/typeahead.js"
    ).read_text()
    assert "typeahead-card" in js and "edit_url" in js and "draft_url" in js
    assert 'document.createElement("a");\n      row.className' not in js


def test_the_units_list_marks_each_column_for_the_phone(client):
    _unit(name="Spyro Gyra - Carnaval", pressing="1st")

    html = client.get("/unitmodelview/list/").get_data(as_text=True)

    assert 'data-col="pressing"' in html
    assert 'data-col="link_column"' in html
    assert 'class="row-actions"' in html
    css = (
        __import__("pathlib").Path(__file__).resolve().parent.parent
        / "fbc/static/css/fbc.css"
    ).read_text()
    assert 'table [data-col="pressing"]' in css and "display: none" in css


# Searching inside the list's filters (#314).


def test_the_search_stays_inside_the_lists_filters(client):
    box = StorageBox(name="Jazz")
    fbc.db.session.add(box)
    fbc.db.session.commit()
    inside = _unit(name="Blue Monk", box=box, record_grade="NM")
    _unit(name="Blue Train", box=box, record_grade="VG")
    _unit(name="Blue Moon", record_grade="NM")

    assert len(_found(client, q="blue")) == 3
    assert len(_found(client, q="blue", **{"_flt_0_record_grade": "NM"})) == 2
    only_box = _found(
        client, q="blue", **{"_flt_0_storage_box": box.id, "_flt_1_record_grade": "NM"}
    )
    assert [u["id"] for u in only_box] == [inside.id]


def test_a_filter_the_search_panel_does_not_offer_is_ignored(client):
    _unit(name="Blue Monk")

    assert len(_found(client, q="blue", **{"_flt_0_nonsense": "x"})) == 1


def test_the_search_leaves_out_archived_units_like_the_list(client):
    shown = _unit(name="Blue Monk")
    hidden = _unit(name="Blue Train", archived=True)

    assert [u["id"] for u in _found(client, q="blue")] == [shown.id]
    both = {u["id"] for u in _found(client, q="blue", archived="all")}
    assert both == {shown.id, hidden.id}
    only = _found(client, q="blue", **{"_flt_0_archived": "y"})
    assert [u["id"] for u in only] == [hidden.id]


def test_a_task_list_searches_only_its_own_units(client):
    # Units needing Drafts leaves out the sold ones.
    inside = _unit(name="Blue Monk")
    _unit(name="Blue Train", sold=True)

    response = client.get("/unitsneedingdraftsview/typeahead?q=blue")

    assert [u["id"] for u in response.get_json()["units"]] == [inside.id]


def test_the_script_sends_the_lists_filters_and_the_page_says_so():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "fbc"
    js = (root / "static/js/typeahead.js").read_text()
    assert '"_flt_"' in js and '"archived"' in js and "window.location.search" in js
    assert 'id="typeahead-note"' in (root / "templates/unit/list.html").read_text()


def test_a_phone_prints_the_storage_box_under_the_name(client):
    box = StorageBox(name="Shelf 7")
    fbc.db.session.add(box)
    fbc.db.session.commit()
    _unit(name="Spyro Gyra - Carnaval", box=box)
    _unit(name="Loose one")

    html = client.get("/unitmodelview/list/").get_data(as_text=True)

    assert html.count('class="row-box text-muted"') == 1
    assert "Shelf 7</div>" in html
    css = (
        __import__("pathlib").Path(__file__).resolve().parent.parent
        / "fbc/static/css/fbc.css"
    ).read_text()
    assert ".row-box { display: none; }" in css
