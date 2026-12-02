"""
Point of Sale: sell several Units in person, at an Event.

The page (fbc/views/pos.py) keeps a cart in the phone. This module is what it
asks of the server: find an unsold Unit, spread a haggled total over the cart,
and save the sale as one Sales Receipt. Records only: Other Items never come
through here.
"""

import logging

from sqlalchemy.exc import IntegrityError

from fbc.core import localtime
from fbc.models.sales import SalesReceipt, unit_weights
from fbc.sales import tags
from fbc.sync import ending

logger = logging.getLogger(__name__)

MAX_RESULTS = 20


class SaleError(Exception):
    """A sale that can't be saved, in words for the person at the table."""


def unit_card(unit):
    """What the page shows for a Unit: enough to tell copies apart."""
    tag = tags.tag_for(unit, "")
    return {
        "id": unit.id,
        "artist": tag.artist,
        "title": tag.title,
        "pressing": tag.pressing,
        "grades": tag.grades,
        "box": unit.storage_box.name if unit.storage_box else "",
        "price": unit.retail_price,
    }


def unsold(unit):
    return unit is not None and not unit.sold and unit.sales_receipt_id is None


def find_unit(unit_id):
    """The unsold Unit with `unit_id`; SaleError saying why not."""
    from fbc import db
    from fbc.models.inventory import Unit

    unit = db.session.get(Unit, unit_id)
    if unit is None:
        raise SaleError("There is no Unit %s." % unit_id)
    if not unsold(unit):
        raise SaleError("Unit %s is already sold." % unit_id)
    return unit


def _like(text):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return "%" + escaped + "%"


def search(text, storage_box_id=None, limit=MAX_RESULTS):
    """
    Unsold Units whose Discogs artist or title, or whose own name, contains
    each word of `text`, optionally in one Storage Box. Discount bin records
    have no tag to scan, so this is how they're found.
    """
    from fbc import db
    from fbc.models.discogs import Artist, DiscogsRelease
    from fbc.models.inventory import Unit

    words = (text or "").split()
    if not words and storage_box_id is None:
        return []
    query = db.session.query(Unit).filter(
        Unit.sold.is_(False), Unit.sales_receipt_id.is_(None)
    )
    if storage_box_id is not None:
        query = query.filter(Unit.storage_box_id == storage_box_id)
    for word in words:
        pattern = _like(word)
        query = query.filter(
            Unit.name.ilike(pattern, escape="\\")
            | Unit.artists.any(Artist.name.ilike(pattern, escape="\\"))
            | Unit.discogs_release.has(
                DiscogsRelease.title.ilike(pattern, escape="\\")
                | DiscogsRelease.artists.any(Artist.name.ilike(pattern, escape="\\"))
            )
        )
    units = query.order_by(Unit.name, Unit.id).limit(limit).all()
    return [unit_card(u) for u in units]


def money(amount):
    return round(float(amount), 2)


def spread_total(units, total):
    """
    {unit id: price}: `total` for the whole cart, split between `units` in
    proportion to their Retail Prices (the weighting a combined receipt
    uses, unit_weights), or evenly when none has one. The prices are to the
    cent and add up to `total`: the last Unit takes the rounding.
    """
    total = money(total)
    if total < 0:
        raise SaleError("The total can't be less than 0.")
    if not units:
        return {}
    weights = unit_weights(
        [(u.id, u.ebay_listing_id, None, u.retail_price) for u in units], {}, {}
    )
    whole = sum(weights.values()) if weights else None
    prices = {}
    for unit in units:
        share = weights[unit.id] / whole if weights else 1 / len(units)
        prices[unit.id] = round(total * share, 2)
    # Rounding leaves a cent or two over or under: the last Unit takes it.
    prices[units[-1].id] = money(prices[units[-1].id] + total - sum(prices.values()))
    return prices


def sales_tax(sold_price, rate):
    """Tax on `sold_price` at `rate` percent, to the cent. Rate None is 0."""
    return round(sold_price * (rate or 0) / 100, 2)


def sell(
    sale_id,
    prices,
    event,
    payment_method=None,
    payment_reference=None,
    tax_rate=None,
    fee_override=None,
    on=None,
):
    """
    Save a cart as one Sales Receipt and mark its Units sold. `prices` is
    {unit id: final price}. `sale_id` is made by the page, so a second save
    of the same sale (pressing Save twice, a retry after a lost reply) gives
    back the receipt the first made: (receipt, True when it already existed).
    Tax is `tax_rate` percent on top of the prices and is kept out of Sold
    Price and Net Sold, as it is money owed.
    """
    from fbc import db
    from fbc.models.inventory import Unit

    if not sale_id:
        raise SaleError("The sale has no ID.")
    existing = db.session.query(SalesReceipt).filter_by(sale_id=sale_id).first()
    if existing is not None:
        return existing, True
    if event is None:
        raise SaleError("Mark an Event active to sell at.")
    if not prices:
        raise SaleError("The cart is empty.")
    units = [find_unit(unit_id) for unit_id in prices]
    if len({u.id for u in units}) != len(units):
        raise SaleError("A Unit is in the cart twice.")
    final = {u.id: money(prices[u.id]) for u in units}
    if any(price < 0 for price in final.values()):
        raise SaleError("A price can't be less than 0.")
    sold_price = money(sum(final.values()))
    receipt = SalesReceipt(
        sale_id=sale_id,
        date=on or localtime.to_local(localtime.utcnow()).date(),
        event=event,
        sold_price=sold_price,
        net_sold=sold_price,
        sales_tax=sales_tax(sold_price, tax_rate),
        payment_method=payment_method,
        payment_reference=(payment_reference or None),
        payment_fee_override=None
        if fee_override in (None, "")
        else money(fee_override),
    )
    receipt.apply_payment_fee()
    db.session.add(receipt)
    db.session.flush()
    for unit in db.session.query(Unit).filter(Unit.id.in_(final)):
        unit.sold = True
        unit.sales_receipt_id = receipt.id
        unit.sold_price = final[unit.id]
    try:
        db.session.commit()
    except IntegrityError:
        # The same sale arrived twice at once and the other one won.
        db.session.rollback()
        existing = db.session.query(SalesReceipt).filter_by(sale_id=sale_id).first()
        if existing is None:
            raise
        return existing, True
    logger.info(
        "In-person sale %s at %s: units %s, receipt %s",
        sale_id,
        event.name,
        ", ".join(str(u.id) for u in units),
        receipt.id,
    )
    # Only now the sale is saved. In the background: eBay and Discogs can be
    # slow or down, and the buyer is waiting at the table.
    ending.end_sold_in_person_later(receipt.id)
    return receipt, False
