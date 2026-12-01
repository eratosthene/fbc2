from fbc import db
from fbc.models.ebay import EbayOrder
from fbc.ebay.tracking import carrier_name, from_fulfillments, tracking_url
from fbc.ebay.listings import add_ebay_listing
from fbc.ebay.orders import add_ebay_order
from test_ebay_saving import _ebay_listing_payload, _ebay_order_payload


def _shipped(order, carrier="USPS", number="9400111899223344556677"):
    order["carrier"] = carrier
    order["tracking_number"] = number
    return order


def test_from_fulfillments_reads_a_tracking_number_and_carrier():
    assert from_fulfillments(
        [
            {
                "fulfillmentId": "1",
                "shipmentTrackingNumber": "9400111899223344556677",
                "shippingCarrierCode": "USPS",
            }
        ]
    ) == ("USPS", "9400111899223344556677")


def test_from_fulfillments_takes_the_first_with_a_number_and_skips_blanks():
    assert from_fulfillments(
        [
            {"shippingCarrierCode": "UPS", "shipmentTrackingNumber": " "},
            {"shippingCarrierCode": "UPS"},
            {"shippingCarrierCode": "UPS", "shipmentTrackingNumber": "1Z999"},
        ]
    ) == ("UPS", "1Z999")


def test_from_fulfillments_when_not_shipped():
    assert from_fulfillments([]) == (None, None)
    assert from_fulfillments(None) == (None, None)


def test_tracking_url_for_known_and_unknown_carriers():
    assert "1Z 9" not in tracking_url("UPS", "1Z 9")
    assert tracking_url("usps", "940").endswith("tLabels=940")
    assert tracking_url("Mystery", "940") is None
    assert carrier_name("FEDEX") == "FedEx"


def test_order_gets_tracking_and_later_orders_syncs_fill_it_in(app):
    add_ebay_listing(_ebay_listing_payload())
    add_ebay_order(_ebay_order_payload())
    order = db.session.query(EbayOrder).one()
    assert order.fmt_tracking() == ""

    add_ebay_order(_shipped(_ebay_order_payload()))
    db.session.refresh(order)
    assert order.tracking_number == "9400111899223344556677"
    assert "tLabels=9400111899223344556677" in str(order.fmt_tracking())

    # An order eBay no longer shows tracking for keeps what it had.
    add_ebay_order(_ebay_order_payload())
    db.session.refresh(order)
    assert order.shipping_carrier == "USPS"


def test_unknown_carrier_shows_text_without_a_link(app):
    add_ebay_listing(_ebay_listing_payload())
    add_ebay_order(_shipped(_ebay_order_payload(), carrier="Mystery", number="AB1"))
    order = db.session.query(EbayOrder).one()
    assert str(order.fmt_tracking()) == "Mystery AB1"
