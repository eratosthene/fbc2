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
