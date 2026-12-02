# ruff: noqa: F811
"""Ending a Unit's online listings once it sells at the Point of Sale."""

import logging

import pytest
from auth import signed_in_client
from fake_discogs import api_error, failing
from test_marketplace_sales import (  # noqa: F401 (fixtures)
    _discogs_listing,
    _ebay_listing,
    _plain_unit,
    _unit,
    discogs,
    ebay_end,
)
from test_point_of_sale import _event, _method

from fbc import db
from fbc.core import devmode
from fbc.models.ebay import EbayDraft, EbayListing
from fbc.models.sales import FAILED, ListingEnd, SalesReceipt
from fbc.sales import pos, tasks
from fbc.sync import ending


@pytest.fixture(autouse=True)
def info_logs(caplog, inline_sync):
    caplog.set_level(logging.INFO)


def _sell(*units, sale_id="s1"):
    receipt, again = pos.sell(
        sale_id, {u.id: 10.0 for u in units}, _event(), payment_method=_method()
    )
    assert not again
    return receipt


def test_a_sale_ends_the_unit_on_both_marketplaces(app, discogs, ebay_end):
    unit = _unit(ebay_listing=_ebay_listing())
    _discogs_listing(unit)

    receipt = _sell(unit)

    assert discogs.calls_to("delete_listing") == [(7001,)]
    assert ebay_end.calls == ["L1"]
    rows = db.session.query(ListingEnd).order_by(ListingEnd.ended_on).all()
    assert [(r.sold_on, r.ended_on, r.status) for r in rows] == [
        ("In person", "Discogs", "ended"),
        ("In person", "eBay", "ended"),
    ]
    assert rows[0].fmt_order() == "In person, receipt %d" % receipt.id
    assert tasks.counts()["failed_endings"] == 0
    assert db.session.get(EbayListing, "L1").ended is True


def test_an_unpublished_ebay_draft_is_deleted(app, discogs, ebay_end):
    unit = _unit()
    draft = EbayDraft(unit_id=unit.id, title="Draft title", status="draft")
    db.session.add(draft)
    db.session.commit()

    _sell(unit)

    assert db.session.query(EbayDraft).count() == 0
    [row] = db.session.query(ListingEnd).all()
    assert row.ended_on == "eBay" and row.listing_ref.startswith("draft ")
    assert ebay_end.calls == []


def test_a_unit_with_no_listings_ends_nothing(app, discogs, ebay_end):
    unit = _unit()

    _sell(unit)

    assert db.session.query(ListingEnd).count() == 0
    assert discogs.names() == [] and ebay_end.calls == []


def test_every_unit_in_a_cart_is_ended(app, discogs, ebay_end):
    one = _unit(ebay_listing=_ebay_listing("L1"))
    two = _plain_unit(ebay_listing=_ebay_listing("L2"))

    _sell(one, two)

    assert sorted(ebay_end.calls) == ["L1", "L2"]
    assert db.session.query(ListingEnd).count() == 2


def test_a_failure_leaves_the_sale_and_a_failed_end_that_is_retried(
    app, discogs, ebay_end
):
    unit = _unit(ebay_listing=_ebay_listing())
    _discogs_listing(unit)
    discogs.fail = failing("delete_listing", api_error(403, "Not yours"))

    receipt = _sell(unit)

    assert db.session.get(SalesReceipt, receipt.id) is not None
    assert unit.sold is True
    assert ebay_end.calls == ["L1"]  # the other marketplace is still ended
    [failed] = db.session.query(ListingEnd).filter_by(status=FAILED).all()
    assert failed.ended_on == "Discogs" and "Not yours" in failed.message
    assert tasks.counts()["failed_endings"] == 1

    discogs.fail = None
    [again] = ending.end_sold_elsewhere()
    assert again.id == failed.id and again.status == "ended"
    assert tasks.counts()["failed_endings"] == 0


def test_an_unexpected_error_still_saves_the_sale(app, discogs, monkeypatch):
    unit = _unit()
    monkeypatch.setattr(
        ending, "_end_unit_listings", lambda *a: (_ for _ in ()).throw(KeyError("x"))
    )

    receipt = _sell(unit)

    assert receipt.id and unit.sold is True


def test_nothing_ends_until_the_sale_is_saved(app, discogs, ebay_end):
    unit = _unit(ebay_listing=_ebay_listing())
    _discogs_listing(unit)

    pos.find_unit(unit.id)
    pos.unit_card(unit)
    with pytest.raises(pos.SaleError):
        pos.sell("s", {unit.id: 5.0}, None, payment_method=_method())

    assert discogs.names() == [] and ebay_end.calls == []


def test_saving_the_same_sale_twice_ends_once(app, discogs, ebay_end):
    unit = _unit(ebay_listing=_ebay_listing())
    event, method = _event(), _method()

    pos.sell("same", {unit.id: 5.0}, event, payment_method=method)
    pos.sell("same", {unit.id: 5.0}, event, payment_method=method)

    assert ebay_end.calls == ["L1"]


def test_a_listing_with_other_unsold_units_stays_up(app, discogs, ebay_end):
    listing = _ebay_listing()
    one = _unit(ebay_listing=listing)
    _plain_unit(ebay_listing=listing)

    _sell(one)

    assert ebay_end.calls == []


def test_dev_mode_only_logs(app, discogs, ebay_end, monkeypatch, caplog):
    unit = _unit(ebay_listing=_ebay_listing())
    _discogs_listing(unit)
    monkeypatch.setattr(devmode, "on", lambda: True)

    receipt = _sell(unit)

    assert receipt.id
    assert discogs.names() == [] and ebay_end.calls == []
    assert db.session.query(ListingEnd).count() == 0
    assert "Dev Mode is turned on" in caplog.text


def test_the_sale_route_answers_even_when_marketplaces_fail(app, discogs, ebay_end):
    client = signed_in_client(app)
    unit = _unit(ebay_listing=_ebay_listing(), retail_price=10.0)
    _discogs_listing(unit)
    _event()
    method = _method()
    discogs.fail = failing("delete_listing", api_error(500, "down"))
    ebay_end.answer["value"] = (False, "eBay is down")

    reply = client.post(
        "/pos/sale",
        json={
            "sale_id": "r",
            "prices": {str(unit.id): 10.0},
            "payment_method_id": method.id,
        },
    ).get_json()

    assert reply["receipt"] and "error" not in reply
    assert db.session.query(ListingEnd).filter_by(status=FAILED).count() == 2


def test_the_ended_listings_list_labels_an_in_person_sale(app, discogs, ebay_end):
    unit = _unit(ebay_listing=_ebay_listing())
    ebay_end.answer["value"] = (False, "eBay is down")
    _sell(unit)

    [row] = db.session.query(ListingEnd).all()

    assert row.fmt_order().startswith("In person, receipt")
    assert "eBay L1" in str(row.fmt_listing())
