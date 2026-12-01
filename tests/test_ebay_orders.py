"""Reading eBay orders from the Fulfillment API (#287): fbc.ebay.client (the
one module that fakes requests here), reading an order, and the orders sync."""

import datetime
import logging
from urllib.parse import parse_qs, unquote

import pytest
import requests
from test_ebay_saving import _ebay_listing_payload
from test_listing import FakeHTTPResponse

import fbc
from fbc import db
from fbc.ebay import client, oauth
from fbc.ebay.listings import add_ebay_listing
from fbc.ebay.orders import from_ebay, is_sale
from fbc.models.ebay import EbayOrder
from fbc.models.sync import SyncRecord
from fbc.sync import jobs


@pytest.fixture(autouse=True)
def info_logs(caplog):
    caplog.set_level(logging.INFO)


def _money(value):
    return {"value": value, "currency": "USD"}


def _order(order_id="12-34567-89012", item_id="111", **changes):
    """A Fulfillment API order shaped as getOrders sends it."""
    order = {
        "orderId": order_id,
        "creationDate": "2026-10-28T10:00:00.123Z",
        "orderPaymentStatus": "PAID",
        "orderFulfillmentStatus": "NOT_STARTED",
        "cancelStatus": {"cancelState": "NONE_REQUESTED", "cancelRequests": []},
        "buyer": {"username": "buyer42"},
        "pricingSummary": {
            "priceSubtotal": _money("26.00"),
            "deliveryCost": _money("5.00"),
            "deliveryDiscount": _money("-0.63"),
            "total": _money("30.37"),
        },
        "lineItems": [
            {
                "lineItemId": "1",
                "legacyItemId": item_id,
                "title": "Record " + item_id,
                "quantity": 1,
                "lineItemCost": _money("10.00"),
            },
            {
                "lineItemId": "2",
                "legacyItemId": "222",
                "title": "Record 222",
                "quantity": 2,
                "lineItemCost": _money("16.00"),
            },
        ],
    }
    order.update(changes)
    return order


def _shipped(order):
    order["orderFulfillmentStatus"] = "FULFILLED"
    order["fulfillmentHrefs"] = ["https://api.ebay.com/.../shipping_fulfillment/1"]
    return order


class FakeEbay:
    """requests.get and post faked for eBay: the token endpoint, and the
    Fulfillment API, which answers from `orders` a page at a time and from
    `fulfillments`, keyed by order ID."""

    def __init__(
        self, monkeypatch, orders=(), fulfillments=None, status=200, policies=None
    ):
        self.policies = policies or {}
        self.orders = list(orders)
        self.fulfillments = fulfillments or {}
        self.status = status
        self.calls = []
        self.sent = []
        self.scopes = []
        monkeypatch.setitem(
            fbc.app.config["EBAY_SETTINGS"], "OAUTH_REFRESH_TOKEN", "refresh"
        )
        monkeypatch.setattr(oauth, "_oauth", {})
        monkeypatch.setattr(requests, "post", self.post)
        monkeypatch.setattr(requests, "get", self.get)

    def post(self, url, **kwargs):
        self.scopes.append(kwargs["data"]["scope"])
        return FakeHTTPResponse(200, {"access_token": "tok", "expires_in": 7200})

    def get(self, url, headers=None, params=None, timeout=None):
        assert headers["Authorization"] == "Bearer tok"
        # The query is in the address, written out; keep it as sent and read it.
        self.sent.append(url)
        url, _, query = url.partition("?")
        if query:
            params = {k: unquote(v[0]) for k, v in parse_qs(query).items()}
            for k in ("limit", "offset"):
                if k in params:
                    params[k] = int(params[k])
        self.calls.append((url, params))
        if self.status != 200:
            return FakeHTTPResponse(self.status, {"errors": [{"message": "No."}]})
        if "/sell/account/v1/" in url:
            assert params["marketplace_id"] == "EBAY_US"
            path = url.rsplit("/", 1)[1]
            key = {
                "fulfillment_policy": "fulfillmentPolicies",
                "return_policy": "returnPolicies",
                "payment_policy": "paymentPolicies",
            }[path]
            return FakeHTTPResponse(200, {"total": 1, key: self.policies.get(path, [])})
        if url.endswith("/shipping_fulfillment"):
            order_id = url.split("/")[-2]
            return FakeHTTPResponse(
                200, {"fulfillments": self.fulfillments.get(order_id, [])}
            )
        limit, offset = params["limit"], params["offset"]
        page = self.orders[offset : offset + limit]
        body = {"total": len(self.orders), "orders": page}
        if offset + limit < len(self.orders):
            body["next"] = "more"
        return FakeHTTPResponse(200, body)


WHEN = datetime.datetime(2026, 10, 28, 10, 0)


# fbc.ebay.client


def test_get_orders_asks_for_the_scope_and_everything_since(app, monkeypatch):
    fake = FakeEbay(monkeypatch, [_order()])

    orders = client.get_orders(WHEN)

    assert [o["orderId"] for o in orders] == ["12-34567-89012"]
    assert fake.scopes == [oauth.FULFILLMENT_SCOPE]
    url, params = fake.calls[0]
    assert url == "https://api.ebay.com/sell/fulfillment/v1/order"
    # No end time: eBay refuses one in the future.
    assert params["filter"] == "creationdate:[2026-10-28T10:00:00.000Z..]"


def test_get_orders_writes_the_query_as_ebays_example_does(app, monkeypatch):
    fake = FakeEbay(monkeypatch, [])

    client.get_orders(WHEN)

    assert fake.sent == [
        "https://api.ebay.com/sell/fulfillment/v1/order"
        "?filter=creationdate:%5B2026-10-28T10:00:00.000Z..%5D&limit=200&offset=0"
    ]


def test_get_orders_reads_every_page(app, monkeypatch):
    many = [_order(order_id="O-" + str(n)) for n in range(450)]
    fake = FakeEbay(monkeypatch, many)

    orders = client.get_orders(WHEN)

    assert len(orders) == 450
    assert [p["offset"] for _, p in fake.calls] == [0, 200, 400]


def test_get_orders_with_nothing_in_the_window(app, monkeypatch):
    FakeEbay(monkeypatch, [])
    assert client.get_orders(WHEN) == []


def test_get_shipping_fulfillments_reads_the_one_order(app, monkeypatch):
    fake = FakeEbay(
        monkeypatch,
        fulfillments={
            "12-1": [{"shipmentTrackingNumber": "940", "shippingCarrierCode": "USPS"}]
        },
    )

    found = client.get_shipping_fulfillments("12-1")

    assert found == [{"shipmentTrackingNumber": "940", "shippingCarrierCode": "USPS"}]
    assert fake.calls[0][0].endswith("/order/12-1/shipping_fulfillment")


@pytest.mark.parametrize("status, text", [(500, "No."), (429, "too many requests")])
def test_a_failed_call_is_an_ebay_error(app, monkeypatch, status, text):
    FakeEbay(monkeypatch, status=status)

    with pytest.raises(client.EbayError) as e:
        client.get_orders(WHEN)

    assert text in str(e.value)


def test_a_401_forgets_the_access_token(app, monkeypatch):
    FakeEbay(monkeypatch, status=401)

    with pytest.raises(client.EbayError):
        client.get_orders(WHEN)

    assert oauth.FULFILLMENT_SCOPE not in oauth._oauth


def test_an_unreachable_ebay_is_an_ebay_error(app, monkeypatch):
    FakeEbay(monkeypatch)

    def down(*args, **kwargs):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(requests, "get", down)

    with pytest.raises(client.EbayError, match="Couldn't reach eBay"):
        client.get_orders(WHEN)


def test_not_connected_is_an_oauth_error(app, monkeypatch):
    monkeypatch.setitem(fbc.app.config["EBAY_SETTINGS"], "OAUTH_REFRESH_TOKEN", None)
    monkeypatch.setattr(oauth, "_oauth", {})

    with pytest.raises(oauth.OAuthError):
        client.get_orders(WHEN)


def test_get_business_policies_reads_the_three_kinds(app, monkeypatch):
    fake = FakeEbay(
        monkeypatch,
        policies={
            "fulfillment_policy": [{"fulfillmentPolicyId": "1", "name": "Media Mail"}],
            "payment_policy": [{"paymentPolicyId": "3", "name": "Immediate pay"}],
        },
    )

    found = client.get_business_policies()

    assert found == {
        "shipping": [{"fulfillmentPolicyId": "1", "name": "Media Mail"}],
        "return": [],
        "payment": [{"paymentPolicyId": "3", "name": "Immediate pay"}],
    }
    assert fake.scopes == [oauth.ACCOUNT_SCOPE]
    assert [u for u, _ in fake.calls] == [
        "https://api.ebay.com/sell/account/v1/fulfillment_policy",
        "https://api.ebay.com/sell/account/v1/return_policy",
        "https://api.ebay.com/sell/account/v1/payment_policy",
    ]


def test_a_failed_policies_call_is_an_ebay_error(app, monkeypatch):
    FakeEbay(monkeypatch, status=500)

    with pytest.raises(client.EbayError, match="shipping policies"):
        client.get_business_policies()


def test_connect_ebay_asks_for_the_account_scope():
    assert oauth.ACCOUNT_SCOPE in oauth.CONSENT_SCOPES


def test_connect_ebay_asks_for_the_fulfillment_scope():
    assert oauth.FULFILLMENT_SCOPE in oauth.CONSENT_SCOPES


# Reading an order


def test_from_ebay_reads_what_fbc_keeps():
    order = from_ebay(_order())

    assert order == {
        "order_id": "12-34567-89012",
        "created_time": datetime.datetime(2026, 10, 28, 10, 0, 0, 123000),
        "buyer": "buyer42",
        "price": 26.0,
        "shipping": 4.37,
        "carrier": None,
        "tracking_number": None,
        "items": [
            {"listing_id": "111", "title": "Record 111", "quantity": 1, "price": 10.0},
            # eBay gives a line's whole cost; fbc keeps the price of one.
            {"listing_id": "222", "title": "Record 222", "quantity": 2, "price": 8.0},
        ],
    }


def test_from_ebay_takes_a_price_discount_off_the_subtotal():
    # An order from the live account: two items, 10% off. The Trading API's
    # Subtotal, which fbc saved, was 13.50; items keep their listing price.
    order = _order(
        pricingSummary={
            "priceSubtotal": _money("15.0"),
            "priceDiscount": _money("-1.5"),
            "deliveryCost": _money("8.78"),
            "deliveryDiscount": _money("-3.66"),
        }
    )

    mapped = from_ebay(order)

    assert (mapped["price"], mapped["shipping"]) == (13.5, 5.12)


def test_from_ebay_reads_tracking_from_the_fulfillments():
    order = from_ebay(
        _shipped(_order()),
        [{"shipmentTrackingNumber": "940", "shippingCarrierCode": "USPS"}],
    )
    assert (order["carrier"], order["tracking_number"]) == ("USPS", "940")


@pytest.mark.parametrize(
    "changes, sale",
    [
        ({}, True),
        ({"orderPaymentStatus": "PARTIALLY_REFUNDED"}, True),
        ({"orderPaymentStatus": "FULLY_REFUNDED"}, True),
        ({"orderPaymentStatus": "PENDING"}, False),
        ({"orderPaymentStatus": "FAILED"}, False),
        ({"cancelStatus": {"cancelState": "CANCELED"}}, False),
        ({"cancelStatus": {"cancelState": "IN_PROGRESS"}}, True),
    ],
)
def test_only_paid_orders_that_were_not_cancelled_are_sales(changes, sale):
    assert is_sale(_order(**changes)) is sale


# The orders sync


def _sync(update=False):
    jobs.sync_ebay_orders(update, 10, "Syncing eBay orders...")


def _listings():
    for item in ("111", "222"):
        add_ebay_listing(_ebay_listing_payload(item_id=item))


def test_the_sync_saves_a_new_order_with_its_tracking(app, monkeypatch):
    _listings()
    fake = FakeEbay(
        monkeypatch,
        [_shipped(_order())],
        {
            "12-34567-89012": [
                {"shipmentTrackingNumber": "940", "shippingCarrierCode": "USPS"}
            ]
        },
    )

    _sync()

    saved = db.session.get(EbayOrder, "12-34567-89012")
    assert (saved.buyer, saved.price, saved.shipping) == ("buyer42", 26.0, 4.37)
    assert (saved.shipping_carrier, saved.tracking_number) == ("USPS", "940")
    assert [(i.ebay_listing_id, i.quantity, i.price) for i in saved.items] == [
        ("111", 1, 10.0),
        ("222", 2, 8.0),
    ]
    assert SyncRecord.last_finished(jobs.ORDERS_SYNC) is not None
    assert fake.scopes == [oauth.FULFILLMENT_SCOPE]


def test_the_sync_skips_unpaid_and_cancelled_orders(app, monkeypatch):
    _listings()
    FakeEbay(
        monkeypatch,
        [
            _order(order_id="A", orderPaymentStatus="PENDING"),
            _order(order_id="B", cancelStatus={"cancelState": "CANCELED"}),
            _order(order_id="C"),
        ],
    )

    _sync()

    assert [o.order_id for o in db.session.query(EbayOrder).all()] == ["C"]


def test_the_sync_reads_shipping_only_for_orders_that_need_it(app, monkeypatch):
    _listings()
    fake = FakeEbay(
        monkeypatch,
        [_order(order_id="NOTHING-SHIPPED"), _shipped(_order(order_id="SHIPPED"))],
    )

    _sync()
    urls = [u for u, _ in fake.calls if u.endswith("/shipping_fulfillment")]
    assert urls == [
        "https://api.ebay.com/sell/fulfillment/v1/order/SHIPPED/shipping_fulfillment"
    ]

    # An order that has its tracking isn't asked about again, unless updating.
    shipped = db.session.get(EbayOrder, "SHIPPED")
    shipped.tracking_number = "940"
    db.session.commit()
    fake.calls.clear()
    _sync()
    assert [u for u, _ in fake.calls if "shipping_fulfillment" in u] == []
    _sync(update=True)
    assert len([u for u, _ in fake.calls if "shipping_fulfillment" in u]) == 1


def test_a_later_sync_fills_in_tracking_and_adds_no_second_order(app, monkeypatch):
    _listings()
    order = _shipped(_order())
    fake = FakeEbay(monkeypatch, [order])

    _sync()
    assert db.session.get(EbayOrder, order["orderId"]).tracking_number is None

    fake.fulfillments[order["orderId"]] = [
        {"shipmentTrackingNumber": "940", "shippingCarrierCode": "USPS"}
    ]
    _sync()

    assert db.session.query(EbayOrder).count() == 1
    assert db.session.get(EbayOrder, order["orderId"]).tracking_number == "940"


def test_the_sync_looks_back_the_days_it_was_given(app, monkeypatch):
    fake = FakeEbay(monkeypatch)

    jobs.sync_ebay_orders(False, 10, "x")
    jobs.sync_ebay_orders(False, 88, "x")

    def start(call):
        return call[1]["filter"].split("[")[1].split("..")[0]

    assert start(fake.calls[1]) < start(fake.calls[0])


def test_the_sync_does_not_finish_when_ebay_refuses(app, monkeypatch, caplog):
    FakeEbay(monkeypatch, status=500)

    _sync()

    assert "No." in caplog.text
    assert SyncRecord.last_finished(jobs.ORDERS_SYNC) is None


def test_a_failure_reading_shipping_still_saves_the_order(app, monkeypatch, caplog):
    _listings()
    FakeEbay(monkeypatch, [_shipped(_order())])

    def fails(order_id):
        raise client.EbayError("Reading shipping for order " + order_id + ": No.")

    monkeypatch.setattr(client, "get_shipping_fulfillments", fails)

    _sync()

    saved = db.session.get(EbayOrder, "12-34567-89012")
    assert saved is not None and saved.tracking_number is None
    assert "Reading shipping for order" in caplog.text
    assert SyncRecord.last_finished(jobs.ORDERS_SYNC) is not None
