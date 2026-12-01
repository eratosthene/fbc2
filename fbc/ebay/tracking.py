"""
Shipment tracking for eBay Orders.

eBay's Fulfillment API gives each order's tracking number and carrier (once
the label is bought on eBay, or the seller uploads them), and that's all: it has
no tracking events or delivered state. Those come only from the carrier, whose
API needs its own account and keys (see "Shipment tracking" in
docs/development.md). So fbc keeps the number and carrier and links to the
carrier's own tracking page, and never calls a carrier itself.
"""

from urllib.parse import quote

# eBay's carrier codes (ShippingCarrierCodeType) to a name and a tracking page.
CARRIERS = {
    "USPS": ("USPS", "https://tools.usps.com/go/TrackConfirmAction?tLabels={}"),
    "UPS": ("UPS", "https://www.ups.com/track?tracknum={}"),
    "FEDEX": ("FedEx", "https://www.fedex.com/fedextrack/?trknbr={}"),
    "DHL": ("DHL", "https://www.dhl.com/us-en/home/tracking.html?tracking-id={}"),
}


def from_fulfillments(fulfillments):
    """
    (carrier, tracking number) from an order's shipping fulfillments (the
    Fulfillment API's shipmentTrackingNumber and shippingCarrierCode), or
    (None, None) while nothing has shipped. An order of several items usually
    ships in one package, so the first number found is used.
    """
    for f in fulfillments or []:
        number = (f.get("shipmentTrackingNumber") or "").strip()
        if number:
            carrier = (f.get("shippingCarrierCode") or "").strip()
            return carrier[:40] or None, number[:40]
    return None, None


def carrier_name(carrier):
    return CARRIERS.get((carrier or "").upper(), (carrier or "", None))[0]


def tracking_url(carrier, number):
    """The carrier's tracking page for number, or None if fbc doesn't know it."""
    page = CARRIERS.get((carrier or "").upper())
    if not page or not number:
        return None
    return page[1].format(quote(number, safe=""))
