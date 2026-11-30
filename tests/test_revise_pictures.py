"""Revise pictures on eBay: a Unit's pictures onto its live listing (#274)."""

import pytest
from auth import signed_in_client
from fake_pictures import jpeg

import fbc
from fbc import db
from fbc.ebay import pictures, revise_pictures
from fbc.models.ebay import EbayListing
from fbc.models.inventory import Unit
from fbc.pictures import store


class FakeEbay:
    def __init__(self, live=(), errors=()):
        self.live = list(live)
        self.errors = list(errors)
        self.calls = []

    def call(self, verb, data):
        self.calls.append((verb, data))
        if self.errors and verb == "ReviseFixedPriceItem":
            return None, {"errors": self.errors, "warnings": [], "fees": []}
        if verb == "GetItem":
            return {"Item": {"PictureDetails": {"PictureURL": self.live}}}, {
                "errors": [],
                "warnings": [],
                "fees": [],
            }
        return {}, {"errors": [], "warnings": ["w"], "fees": []}


@pytest.fixture
def ebay(monkeypatch):
    fake = FakeEbay(live=["https://i.ebayimg.com/old.jpg"])
    monkeypatch.setattr(revise_pictures.api, "_call", fake.call)
    monkeypatch.setattr(
        pictures,
        "upload_picture",
        lambda f, name, ct=None: (
            "https://i.ebayimg.com/" + name,
            {"errors": [], "warnings": [], "fees": []},
        ),
    )
    return fake


@pytest.fixture
def unit(app):
    db.session.add(
        EbayListing(item_id="55", title="Carnaval", price=9.5, url="https://x/55")
    )
    unit = Unit(name="Carnaval", ebay_listing_id="55")
    db.session.add(unit)
    db.session.commit()
    for color in ("red", "blue"):
        store.add(unit, jpeg(60, 40, color=color), color + ".jpg")
    db.session.commit()
    return unit


def test_revise_sends_the_pictures_in_order_and_nothing_else(ebay, unit):
    done, messages = revise_pictures.revise(unit)

    assert done and messages == ["w"]
    verb, data = ebay.calls[-1]
    assert verb == "ReviseFixedPriceItem"
    assert data == {
        "Item": {
            "ItemID": "55",
            "PictureDetails": {
                "PictureURL": [
                    "https://i.ebayimg.com/unit-%d-1.jpg" % unit.id,
                    "https://i.ebayimg.com/unit-%d-2.jpg" % unit.id,
                ]
            },
        }
    }


def test_revise_follows_a_new_order(ebay, unit):
    store.make_first(store.for_unit(unit)[1])
    db.session.commit()
    first = store.for_unit(unit)[0]
    revise_pictures.revise(unit)
    sent = ebay.calls[-1][1]["Item"]["PictureDetails"]["PictureURL"]
    assert sent[0] == first.ebay_url


def test_revise_reports_what_eBay_refuses(monkeypatch, unit):
    fake = FakeEbay(errors=["Auction has bids."])
    monkeypatch.setattr(revise_pictures.api, "_call", fake.call)
    monkeypatch.setattr(
        pictures,
        "upload_picture",
        lambda f, n, ct=None: ("u/" + n, {"errors": [], "warnings": [], "fees": []}),
    )
    done, messages = revise_pictures.revise(unit)
    assert not done and messages == ["Auction has bids."]


def test_a_failed_upload_stops_before_the_revise(monkeypatch, ebay, unit):
    monkeypatch.setattr(
        pictures,
        "upload_picture",
        lambda f, n, ct=None: (None, {"errors": ["no"], "warnings": [], "fees": []}),
    )
    done, messages = revise_pictures.revise(unit)
    assert not done and messages == ["no", "no"]
    assert not [c for c in ebay.calls if c[0] == "ReviseFixedPriceItem"]


@pytest.mark.parametrize(
    "change, text",
    [
        (lambda u: setattr(u, "ebay_listing_id", None), "no eBay listing"),
        (lambda u: setattr(u, "sold", True), "sold"),
        (lambda u: setattr(db.session.get(EbayListing, "55"), "ended", True), "ended"),
        (
            lambda u: setattr(db.session.get(EbayListing, "55"), "pick_from_box_id", 1),
            "mystery box",
        ),
    ],
)
def test_it_refuses_when_there_is_no_live_listing(ebay, unit, change, text):
    change(unit)
    db.session.commit()
    done, messages = revise_pictures.revise(unit)
    assert not done and text in messages[0]
    assert ebay.calls == []


def test_it_refuses_a_unit_with_no_pictures(ebay, unit):
    for p in store.for_unit(unit):
        store.remove(p)
    db.session.commit()
    done, messages = revise_pictures.revise(unit)
    assert not done and "no pictures" in messages[0]


def test_dev_mode_sends_nothing(monkeypatch, ebay, unit):
    monkeypatch.setitem(fbc.app.config, "DEV_MODE", True)
    done, messages = revise_pictures.revise(unit)
    assert not done and "Dev Mode" in messages[0]
    assert revise_pictures.preview(unit)["errors"]
    assert ebay.calls == []


def test_preview_counts_what_eBay_has_and_will_have(ebay, unit):
    plan = revise_pictures.preview(unit)
    assert (plan["now"], plan["after"], plan["same"]) == (1, 2, False)


def test_page_previews_then_posts(app, ebay, unit):
    client = signed_in_client(app)
    page = client.get("/unitpictures/ebay/%d" % unit.id).get_data(as_text=True)
    assert "eBay shows 1 picture now" in page and "It will show 2" in page
    assert not [c for c in ebay.calls if c[0] == "ReviseFixedPriceItem"]

    client.post("/unitpictures/ebay/%d" % unit.id)
    assert [c for c in ebay.calls if c[0] == "ReviseFixedPriceItem"]


def test_pictures_page_links_only_for_a_listed_unit(app, ebay, unit):
    client = signed_in_client(app)
    url = "/unitpictures/ebay/%d" % unit.id
    assert url in client.get("/unitpictures/show/%d" % unit.id).get_data(as_text=True)
    unit.ebay_listing_id = None
    db.session.commit()
    assert url not in client.get("/unitpictures/show/%d" % unit.id).get_data(
        as_text=True
    )


def test_the_listings_links_column_has_the_revise_link_for_a_live_listing(app, unit):
    html = str(db.session.get(EbayListing, "55").link_column())
    assert 'href="https://x/55"' in html
    assert "/unitpictures/ebay/%d" % unit.id in html
    assert "/unitpictures/show/%d" % unit.id in html
    assert "/unit/show/%d" % unit.id in html.lower() or "Unit</a>" in html


def test_the_links_column_leaves_out_revise_when_it_cant_be_done(app, unit):
    listing = db.session.get(EbayListing, "55")
    listing.ended = True
    db.session.commit()
    assert "/unitpictures/ebay/" not in str(listing.link_column())
    assert "Pictures</a>" in str(listing.link_column())
    unit.sold = True
    db.session.commit()
    assert str(listing.link_column()) == '<a href="https://x/55">eBay:Listing</a>'


def test_the_listings_list_shows_the_links_column(app, unit):
    page = signed_in_client(app).get("/ebaylistingmodelview/list/")
    html = page.get_data(as_text=True)
    assert "Links" in html and "/unitpictures/ebay/%d" % unit.id in html
