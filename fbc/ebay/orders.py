"""Saving eBay orders that a sync reads from eBay, and their tracking."""

import datetime
import logging

from fbc.ebay import tracking

logger = logging.getLogger()


def _money(amount):
    """An amount from eBay ({"value": "4.37", "currency": "USD"}) as a float, or None."""
    try:
        return float(amount["value"])
    except (KeyError, TypeError, ValueError):
        return None


# A paid order, even one since refunded, is a sale. Pending and failed
# payments aren't (GetOrders only gave orders whose checkout was complete).
SOLD_PAYMENT_STATUSES = ("PAID", "PARTIALLY_REFUNDED", "FULLY_REFUNDED")


def is_sale(order):
    """Whether a Fulfillment API order is a paid one that wasn't cancelled."""
    if order.get("orderPaymentStatus") not in SOLD_PAYMENT_STATUSES:
        return False
    return (order.get("cancelStatus") or {}).get("cancelState") != "CANCELED"


def wants_tracking(order):
    """Whether a Fulfillment API order has shipping fulfillments to read."""
    return bool(order.get("fulfillmentHrefs"))


def _created_time(text):
    """eBay's UTC timestamp ("2026-10-28T10:00:00.123Z") as a naive datetime."""
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).replace(
        tzinfo=None
    )


def _per_unit(line):
    """What one of a line item's units cost: eBay gives the line's whole cost."""
    cost = _money(line.get("lineItemCost"))
    try:
        quantity = int(line.get("quantity") or 1)
    except ValueError:
        quantity = 1
    return None if cost is None else round(cost / max(quantity, 1), 2)


def _subtotal(order):
    """
    What the items cost the buyer: the subtotal less any price discount. The
    Trading API's Subtotal was after discounts, and so is what fbc saved.
    """
    summary = order.get("pricingSummary") or {}
    subtotal = _money(summary.get("priceSubtotal"))
    if subtotal is None:
        return None
    # eBay gives a discount as a negative amount.
    return round(subtotal + (_money(summary.get("priceDiscount")) or 0), 2)


def _shipping(order):
    """What the buyer paid for shipping: the delivery cost less any discount."""
    summary = order.get("pricingSummary") or {}
    cost = _money(summary.get("deliveryCost"))
    if cost is None:
        return None
    # eBay gives a discount as a negative amount.
    return round(cost + (_money(summary.get("deliveryDiscount")) or 0), 2)


def from_ebay(order, fulfillments=None):
    """
    A Fulfillment API order as fbc keeps it, for add_ebay_order: a dict of
    order_id, created_time, buyer, price (the items' subtotal), shipping,
    carrier, tracking_number, and items (listing_id, title, quantity and the
    price of one). `fulfillments` is its shipping fulfillments, if they were
    read.
    """
    items = []
    for line in order.get("lineItems") or []:
        try:
            quantity = int(line.get("quantity") or 1)
        except ValueError:
            quantity = 1
        items.append(
            {
                "listing_id": line["legacyItemId"],
                "title": line.get("title") or "",
                "quantity": quantity,
                "price": _per_unit(line),
            }
        )
    carrier, number = tracking.from_fulfillments(fulfillments)
    return {
        "order_id": order["orderId"],
        "created_time": _created_time(order["creationDate"]),
        "buyer": (order.get("buyer") or {}).get("username"),
        "price": _subtotal(order),
        "shipping": _shipping(order),
        "carrier": carrier,
        "tracking_number": number,
        "items": items,
    }


def order_items(order):
    """EbayOrderItems for every item bought on an order (see from_ebay)."""
    from fbc.models.ebay import EbayOrderItem

    return [
        EbayOrderItem(
            ebay_listing_id=i["listing_id"],
            title=i["title"][:100],
            quantity=i["quantity"],
            price=i["price"],
        )
        for i in order["items"]
    ]


def update_tracking(order, ebay_order):
    """Keep an order's tracking as eBay has it; a blank never wipes it."""
    if ebay_order["tracking_number"]:
        order.shipping_carrier = ebay_order["carrier"]
        order.tracking_number = ebay_order["tracking_number"]


def add_ebay_order(order):
    """
    Add an order (see from_ebay), with every item on it, if its first item's
    listing is in fbc. An order fbc already has only gets the items and
    shipping it was synced without, from before fbc kept them.
    """
    from fbc import db

    logger.debug(order)
    order_id = order["order_id"]
    price = order["price"]
    buyer = order["buyer"]
    created_time = order["created_time"]
    items = order_items(order)
    if not items:
        logger.warning("No items on eBay order " + str(order_id))
        return
    carrier = order["carrier"]
    tracking_number = order["tracking_number"]
    title = items[0].title
    ebay_listing_id = items[0].ebay_listing_id
    shipping = order["shipping"]
    from fbc.models.ebay import EbayListing
    from fbc.models.ebay import EbayOrder

    ebay_listing = (
        db.session.query(EbayListing).filter_by(item_id=ebay_listing_id).first()
    )
    if not ebay_listing:
        logger.warn("No eBay listing in DB for " + str(ebay_listing_id))
        # TODO: should we make orders for things without listings?
    else:
        logger.info("Found eBay listing " + str(ebay_listing))
        # TODO: make this whole thing atomic instead of if/then
        ebay_order = db.session.query(EbayOrder).filter_by(order_id=order_id).first()
        if not ebay_order:
            ebay_order = EbayOrder(
                order_id=order_id,
                price=price,
                shipping=shipping,
                shipping_carrier=carrier,
                tracking_number=tracking_number,
                buyer=buyer,
                created_time=created_time,
                title=title,
                ebay_listing_id=ebay_listing.item_id,
                items=items,
            )
            db.session.add(ebay_order)
        else:
            logger.debug("Order already exists!")
            if not ebay_order.items:
                ebay_order.items = items
            if ebay_order.shipping is None:
                ebay_order.shipping = shipping
            update_tracking(ebay_order, order)
        db.session.commit()
        db.session.refresh(ebay_order)
        logger.debug(ebay_order)
