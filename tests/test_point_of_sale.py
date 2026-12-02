"""Point of Sale: the cart's sale, its search and the pages behind it."""

import datetime

import pytest
from auth import signed_in_client

import fbc
from fbc.models.discogs import Artist, DiscogsRelease
from fbc.models.events import Event
from fbc.models.inventory import StorageBox, Unit
from fbc.models.sales import PAYMENT_FEE, PaymentMethod, SalesReceipt, earnings_totals
from fbc.sales import pos


@pytest.fixture(autouse=True)
def _inline_endings(inline_sync):
    """Selling ends listings in a background thread; run it inline."""


@pytest.fixture
def client(app):
    return signed_in_client(app)


def _event(active=True, rate=8.25):
    event = Event(
        name="Record Fair",
        start_date=datetime.date(2026, 12, 5),
        end_date=datetime.date(2026, 12, 6),
        sales_tax_rate=rate,
        active=active,
    )
    fbc.db.session.add(event)
    fbc.db.session.commit()
    return event


def _unit(name="Unit", price=10.0, artist=None, title=None, box=None, **kwargs):
    unit = Unit(name=name, retail_price=price, storage_box=box, **kwargs)
    if artist or title:
        release = DiscogsRelease(
            release_id=1000 + (len(fbc.db.session.query(Unit).all())), title=title
        )
        unit.discogs_release = release
        if artist:
            release.artists = [Artist(artist_id=release.release_id, name=artist)]
    fbc.db.session.add(unit)
    fbc.db.session.commit()
    return unit


def _method(percent=0.0, fixed=0.0):
    method = PaymentMethod(name="Card", fee_percent=percent, fixed_fee=fixed)
    fbc.db.session.add(method)
    fbc.db.session.commit()
    return method


def _cart():
    return [_unit("A", 10.0), _unit("B", 20.0), _unit("C", 30.0)]


def test_per_item_prices_make_one_receipt(app):
    event, method = _event(), _method()
    a, b, c = _cart()

    receipt, again = pos.sell(
        "sale-1",
        {a.id: 8.0, b.id: 15.0, c.id: 25.0},
        event,
        payment_method=method,
        payment_reference="PP-1",
        tax_rate=10,
    )

    assert not again
    assert receipt.sold_price == 48.0
    assert receipt.sales_tax == 4.8
    assert receipt.event is event
    assert receipt.payment_reference == "PP-1"
    assert [(u.sold, u.sold_price) for u in (a, b, c)] == [
        (True, 8.0),
        (True, 15.0),
        (True, 25.0),
    ]
    assert {u.sales_receipt_id for u in (a, b, c)} == {receipt.id}
    assert receipt.where_sold() == "Record Fair"


def test_whole_cart_total_is_spread_by_retail_price(app):
    a, b, c = _cart()  # 10, 20, 30: a sixth, a third, a half

    prices = pos.spread_total([a, b, c], 48.0)

    assert prices == {a.id: 8.0, b.id: 16.0, c.id: 24.0}


def test_spread_total_adds_up_to_the_cent(app):
    units = [_unit(str(i), 10.0) for i in range(3)]

    prices = pos.spread_total(units, 10.0)

    assert round(sum(prices.values()), 2) == 10.0
    assert sorted(prices.values()) == [3.33, 3.33, 3.34]


def test_spread_total_is_even_when_no_unit_has_a_price(app):
    units = [_unit("x", None), _unit("y", None)]
    assert list(pos.spread_total(units, 9.0).values()) == [4.5, 4.5]


def test_a_spread_total_saves_like_per_item_prices(app):
    event, method = _event(), _method()
    units = _cart()

    receipt, _ = pos.sell(
        "sale-2", pos.spread_total(units, 48.0), event, payment_method=method
    )

    assert receipt.sold_price == 48.0
    assert [u.sold_price for u in units] == [8.0, 16.0, 24.0]


def test_saving_twice_makes_one_receipt(app):
    event, method = _event(), _method()
    a, b, _ = _cart()
    prices = {a.id: 5.0, b.id: 6.0}

    first, again1 = pos.sell("same-sale", prices, event, payment_method=method)
    second, again2 = pos.sell("same-sale", prices, event, payment_method=method)

    assert (again1, again2) == (False, True)
    assert second.id == first.id
    assert fbc.db.session.query(SalesReceipt).count() == 1


def test_a_sold_unit_cant_be_added_or_sold_again(app):
    event, method = _event(), _method()
    a, b, _ = _cart()
    pos.sell("one", {a.id: 5.0}, event, payment_method=method)

    with pytest.raises(pos.SaleError, match="already sold"):
        pos.find_unit(a.id)
    with pytest.raises(pos.SaleError, match="already sold"):
        pos.sell("two", {a.id: 5.0, b.id: 5.0}, event, payment_method=method)
    # Nothing from the refused sale was saved.
    assert fbc.db.session.query(SalesReceipt).count() == 1
    assert b.sold is False


def test_a_sale_needs_an_event_and_a_cart(app):
    a = _cart()[0]
    with pytest.raises(pos.SaleError, match="Event"):
        pos.sell("x", {a.id: 1.0}, None)
    with pytest.raises(pos.SaleError, match="empty"):
        pos.sell("y", {}, _event())


def test_tax_is_kept_out_of_net_sold_and_totals(app):
    event, method = _event(), _method()
    a, b, _ = _cart()
    receipt, _ = pos.sell(
        "tax", {a.id: 40.0, b.id: 60.0}, event, payment_method=method, tax_rate=8.25
    )

    assert receipt.sales_tax == 8.25
    assert receipt.sold_price == 100.0
    assert receipt.net_sold == 100.0
    totals = earnings_totals()
    assert (totals["gross"], totals["net"]) == (100.0, 100.0)


def test_the_payment_fee_is_a_line_and_can_be_overridden(app):
    event = _event()
    method = _method(percent=3.0, fixed=0.5)
    a, b, _ = _cart()

    receipt, _ = pos.sell("fee", {a.id: 40.0, b.id: 60.0}, event, payment_method=method)
    assert [x.amount for x in receipt.lines if x.kind == PAYMENT_FEE] == [-3.5]
    assert receipt.net_sold == 96.5

    c = _unit("C2", 10.0)
    other, _ = pos.sell(
        "fee2", {c.id: 10.0}, event, payment_method=method, fee_override=0.25
    )
    assert other.net_sold == 9.75


def test_search_finds_a_unit_by_artist_by_title_and_by_its_own_name(app):
    box = StorageBox(name="Discount Bin")
    fbc.db.session.add(box)
    coltrane = _unit(
        "my name",
        24.5,
        artist="John Coltrane",
        title="Blue Train",
        box=box,
        pressing="US 1957",
        record_grade="VG+",
        sleeve_grade="VG",
    )
    _unit("Other", 5.0, artist="Miles Davis", title="Kind of Blue")
    _unit("Bargain Jazz Mix", 3.0)

    by_artist = pos.search("coltrane")
    by_title = pos.search("blue tr")
    by_name = pos.search("bargain")

    assert [r["id"] for r in by_artist] == [coltrane.id]
    assert [r["id"] for r in by_title] == [coltrane.id]
    assert len(by_name) == 1 and by_name[0]["price"] == 3.0
    assert by_artist[0] == {
        "id": coltrane.id,
        "artist": "John Coltrane",
        "title": "Blue Train",
        "pressing": "US 1957",
        "grades": "Disc VG+ / Cover VG",
        "box": "Discount Bin",
        "price": 24.5,
    }
    # Every word has to match, in any order.
    assert [r["id"] for r in pos.search("train john")] == [coltrane.id]
    assert pos.search("coltrane davis") == []


def test_search_filters_by_storage_box_and_skips_sold_units(app):
    bin_a, bin_b = StorageBox(name="A"), StorageBox(name="B")
    fbc.db.session.add_all([bin_a, bin_b])
    in_a = _unit("x1", artist="Same Band", title="One", box=bin_a)
    in_b = _unit("x2", artist="Same Band", title="Two", box=bin_b)
    gone = _unit("x3", artist="Same Band", title="Three", box=bin_a)
    gone.sold = True
    fbc.db.session.commit()

    assert {r["id"] for r in pos.search("same")} == {in_a.id, in_b.id}
    assert [r["id"] for r in pos.search("same", bin_b.id)] == [in_b.id]
    # A box alone lists what's in it, for flipping through a bin.
    assert [r["id"] for r in pos.search("", bin_a.id)] == [in_a.id]
    assert pos.search("") == []


def test_search_treats_percent_as_text(app):
    _unit("100% Hits")
    _unit("Other")
    assert len(pos.search("%")) == 1


# The routes.


def test_the_page_says_when_no_event_is_active(client):
    assert b"No Event is active" in client.get("/pos/").data


def test_the_page_lists_methods_and_boxes_for_an_active_event(client):
    _event()
    _method()
    fbc.db.session.add(StorageBox(name="Dollar Bin"))
    fbc.db.session.commit()

    page = client.get("/pos/").data.decode()

    assert "Record Fair" in page and "Card" in page and "Dollar Bin" in page
    assert 'data-tax-rate="8.25"' in page


def test_the_page_loads_the_qr_reader_for_browsers_without_one(client):
    _event()

    page = client.get("/pos/").data.decode()

    # Firefox and Safari have no BarcodeDetector, so jsQR has to load first.
    assert page.index("js/jsQR.js") < page.index("js/pos.js")
    assert client.get("/static/js/jsQR.js").status_code == 200


def test_the_routes_search_add_spread_and_save(client):
    _event()
    method = _method()
    a, b, _ = _cart()

    assert client.get("/pos/search?q=A").get_json()["units"][0]["id"] == a.id
    assert client.get("/pos/unit/%d" % a.id).get_json()["unit"]["price"] == 10.0
    assert client.get("/pos/unit/999").status_code == 404
    spread = client.post("/pos/spread", json={"ids": [a.id, b.id], "total": 24})
    assert spread.get_json()["prices"] == {str(a.id): 8.0, str(b.id): 16.0}

    body = {
        "sale_id": "abc",
        "prices": {str(a.id): 8.0, str(b.id): 16.0},
        "tax_rate": 10,
        "payment_method_id": method.id,
        "reference": "r1",
    }
    first = client.post("/pos/sale", json=body).get_json()
    second = client.post("/pos/sale", json=body).get_json()

    assert first["again"] is False and second["again"] is True
    assert first["receipt"] == second["receipt"]
    assert first["sales_tax"] == 2.4
    assert fbc.db.session.query(SalesReceipt).count() == 1
    assert client.get("/pos/unit/%d" % a.id).status_code == 404  # sold now


def test_saving_needs_a_payment_method_and_an_event(client):
    a = _cart()[0]
    body = {"sale_id": "z", "prices": {str(a.id): 1.0}}
    assert "Choose how" in client.post("/pos/sale", json=body).get_json()["error"]
    body["payment_method_id"] = _method().id
    assert "Event" in client.post("/pos/sale", json=body).get_json()["error"]
    assert a.sold is False


def test_a_tag_scan_adds_to_the_cart_only_while_an_event_is_active(client):
    unit = _cart()[0]

    off = client.get("/u/%d" % unit.id)
    assert "/unitmodelview/show/" in off.headers["Location"].lower()

    _event()
    on = client.get("/u/%d" % unit.id)
    assert on.headers["Location"].endswith("/pos/?add=%d" % unit.id)

    unit.sold = True
    fbc.db.session.commit()
    sold = client.get("/u/%d" % unit.id)
    assert "/unitmodelview/show/" in sold.headers["Location"].lower()
