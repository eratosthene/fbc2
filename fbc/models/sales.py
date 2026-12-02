from flask_appbuilder import Model
from flask_appbuilder.models.decorators import renders
from markupsafe import Markup
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    false,
    true,
)
from sqlalchemy.orm import relationship

# SalesReceipt.event names Event, which has to be mapped by the time it is used.
import fbc.models.events  # noqa: F401

# SalesReceiptLine.kind is eBay's transactionType (SALE, SHIPPING_LABEL,
# REFUND, NON_SALE_CHARGE...) for a whole transaction, or one of these.
FEE = "FEE"  # one of eBay's fees, taken out of a sale
# Discogs's selling fee. Its API gives no payment processing fee, so this is
# the only Discogs fee a receipt can show until Net Sold is corrected by hand.
DISCOGS_FEE = "DISCOGS_SELLING_FEE"
# What a payment method took out of an in-person sale (see PaymentMethod).
PAYMENT_FEE = "PAYMENT_FEE"
PAYMENT_FEE_LABEL = "Payment fee"
MANUAL = "MANUAL"  # what's left when Net Sold differs from eBay's lines
MANUAL_LABEL = "Manual adjustment"

# What reports total each line as. Anything else is "other".
CATEGORY_LABELS = {
    "sales": "Sales",
    "ebay_fees": "eBay fees",
    "discogs_fees": "Discogs fees",
    "payment_fees": "Payment fees",
    "ad_fees": "Ad fees",
    "labels": "Shipping labels",
    "refunds": "Refunds",
    "other_fees": "Other fees",
    "adjustments": "Manual adjustments",
    "other": "Other",
}
KIND_CATEGORIES = {
    "SALE": "sales",
    FEE: "ebay_fees",
    PAYMENT_FEE: "payment_fees",
    "SHIPPING_LABEL": "labels",
    "REFUND": "refunds",
    "NON_SALE_CHARGE": "other_fees",
    MANUAL: "adjustments",
}


# eBay's feeTypes for ads, and for the fees it takes for selling an order.
# eBay sometimes bills a selling fee as a NON_SALE_CHARGE of its own rather
# than taking it out of the sale, and it's still an eBay fee then.
AD_FEE_TYPES = {"AD_FEE", "PREMIUM_AD_FEES"}
SELLING_FEE_TYPES = {
    "FINAL_VALUE_FEE",
    "FINAL_VALUE_FEE_FIXED_PER_ORDER",
    "FINAL_VALUE_SHIPPING_FEE",
    "BELOW_STANDARD_FEE",
    "BELOW_STANDARD_SHIPPING_FEE",
    "HIGH_ITEM_NOT_AS_DESCRIBED_FEE",
    "HIGH_ITEM_NOT_AS_DESCRIBED_SHIPPING_FEE",
    "INTERNATIONAL_FEE",
    "REGULATORY_OPERATING_FEE",
    "PAYMENT_PROCESSING_FEE",
}


def line_category(kind, fee_type=None):
    """Which of CATEGORY_LABELS a line of `kind` and `fee_type` counts in."""
    if fee_type == DISCOGS_FEE:
        return "discogs_fees"
    if fee_type in AD_FEE_TYPES:
        return "ad_fees"
    if kind == "NON_SALE_CHARGE" and fee_type in SELLING_FEE_TYPES:
        return "ebay_fees"
    return KIND_CATEGORIES.get(kind, "other")


def item_prices(orders):
    """{listing id: what one Unit on it sold for} from `orders`' items."""
    prices = {}
    for order in orders:
        for item in order.items:
            if item.ebay_listing_id and item.price is not None:
                prices.setdefault(item.ebay_listing_id, item.price)
    return prices


def unit_weights(units, item_prices, listing_prices):
    """
    How a Sales Receipt's prices are split between its `units` ([(unit id,
    listing id, Unit.sold_price, Unit.retail_price)]): {unit id: weight}.
    Each Unit's weight is the first of these it has: its sold price, its
    order's item price (`item_prices`, {listing id: price}), its listing's
    asking price (`listing_prices`) or its Retail Price. A Unit with none of
    them counts as the average of the others. None to split them evenly:
    for a single Unit, or when no Unit has a price.
    """
    if len(units) <= 1:
        return None
    prices = {}
    for unit_id, listing_id, sold_price, retail_price in units:
        price = sold_price
        if price is None:
            price = item_prices.get(listing_id, listing_prices.get(listing_id))
        if price is None:
            price = retail_price
        prices[unit_id] = price
    known = [p for p in prices.values() if p is not None]
    if not known or sum(known) <= 0:
        return None
    average = sum(known) / len(known)
    return {
        unit_id: price if price is not None else average
        for unit_id, price in prices.items()
    }


def unit_share(amount, unit_id, weights, count):
    """`unit_id`'s part of `amount`, split between `count` Units by `weights`."""
    if weights is None:
        return amount / count
    return amount * weights[unit_id] / sum(weights.values())


def fmt_money(amount):
    """$4.63, or -$4.63 below 0."""
    return ("-" if amount < 0 else "") + "$" + f"{abs(amount):.2f}"


# The eBay orders a Sales Receipt covers: one, or several shipped together.
# An order should be on one receipt, but orders of several Units were split
# into a receipt per Unit by hand before Ship This handled them, and
# combine_receipts puts those back together.
sales_receipt_ebay_order = Table(
    "sales_receipt_ebay_order",
    Model.metadata,
    Column(
        "sales_receipt_id",
        Integer,
        ForeignKey("sales_receipt.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "ebay_order_id",
        String(20),
        ForeignKey("ebay_order.order_id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)


# The Discogs orders a Sales Receipt covers. Ship This makes one receipt per
# Discogs order, but the table matches the eBay one so a receipt can go on
# covering more than one, as eBay's can.
sales_receipt_discogs_order = Table(
    "sales_receipt_discogs_order",
    Model.metadata,
    Column(
        "sales_receipt_id",
        Integer,
        ForeignKey("sales_receipt.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "discogs_order_id",
        String(30),
        ForeignKey("discogs_order.order_id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)


# Seeded by the migration that adds the table, and by setup-db on a new
# database: (name, fee percent, fixed fee). Cash and Zelle cost nothing; the
# others start at no fee too, as the owner types in what each really charges.
DEFAULT_PAYMENT_METHODS = [
    ("Cash", 0.0, 0.0),
    ("PayPal", 0.0, 0.0),
    ("Venmo", 0.0, 0.0),
    ("Cash App", 0.0, 0.0),
    ("Zelle", 0.0, 0.0),
]


class PaymentMethod(Model):
    """
    A way a buyer can pay in person, and the fee it costs: a percent of the
    sale plus a fixed amount, such as 2.29% + $0.09. A plain table: fbc
    doesn't take the payment, it only works out the fee (SalesReceipt.
    apply_payment_fee). Add a method here to take another system.
    """

    __tablename__ = "payment_method"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, unique=True)
    fee_percent = Column(Float, nullable=False, default=0.0, server_default="0")
    fixed_fee = Column(Float, nullable=False, default=0.0, server_default="0")
    active = Column(Boolean, nullable=False, default=True, server_default=true())

    def fee_for(self, amount):
        """The fee on a sale of `amount`, to the cent."""
        return round((amount or 0) * (self.fee_percent or 0) / 100, 2) + round(
            self.fixed_fee or 0, 2
        )

    def fmt_fee(self):
        parts = []
        if self.fee_percent:
            parts.append(f"{self.fee_percent:g}%")
        if self.fixed_fee:
            parts.append(fmt_money(self.fixed_fee))
        return " + ".join(parts) or "none"

    def __repr__(self):
        return self.name or ""


def seed_payment_methods():
    """Add DEFAULT_PAYMENT_METHODS to an empty table. Returns how many."""
    from fbc import db

    if db.session.query(PaymentMethod.id).first() is not None:
        return 0
    for name, percent, fixed in DEFAULT_PAYMENT_METHODS:
        db.session.add(PaymentMethod(name=name, fee_percent=percent, fixed_fee=fixed))
    db.session.commit()
    return len(DEFAULT_PAYMENT_METHODS)


class SalesReceipt(Model):
    __tablename__ = "sales_receipt"
    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(Date, nullable=False)
    ebay_orders = relationship(
        "EbayOrder",
        secondary=sales_receipt_ebay_order,
        back_populates="sales_receipts",
        order_by="EbayOrder.created_time",
    )
    discogs_orders = relationship(
        "DiscogsOrder",
        secondary=sales_receipt_discogs_order,
        back_populates="sales_receipts",
        order_by="DiscogsOrder.created_time",
    )
    sold_price = Column(Float)
    net_sold = Column(Float)
    # Free text, for what the receipt can't say itself, such as "sold in
    # person to a friend" on one with no order.
    notes = Column(Text)
    # How an in-person sale was paid, and the payment app's transaction ID.
    payment_method_id = Column(
        Integer, ForeignKey("payment_method.id", ondelete="SET NULL"), index=True
    )
    payment_method = relationship("PaymentMethod")
    payment_reference = Column(String(100))
    # The fee that really came off, when it differs from the method's.
    payment_fee_override = Column(Float)
    # An in-person sale (the Point of Sale): the Event it was made at, the
    # sales tax charged on top of Sold Price, and the ID the page made for
    # the sale, so saving it twice can't make two receipts. The tax is money
    # owed, so it's in none of Sold Price, Net Sold or the lines.
    event_id = Column(Integer, ForeignKey("event.id", ondelete="SET NULL"), index=True)
    event = relationship("Event")
    sales_tax = Column(Float)
    sale_id = Column(String(36), unique=True)
    # Hidden from the lists by default; see fbc/sales/archive.py.
    archived = Column(
        Boolean, nullable=False, default=False, server_default=false(), index=True
    )
    # How eBay's earnings add up to net_sold. Receipts from before these
    # were kept, or with no eBay lines at all, have none.
    lines = relationship(
        "SalesReceiptLine",
        back_populates="sales_receipt",
        cascade="all, delete-orphan",
        order_by="SalesReceiptLine.id",
    )

    def order_ids(self):
        """The eBay orders' ids, for eBay's earnings."""
        return [order.order_id for order in self.ebay_orders]

    def marketplace(self):
        """Where it sold: "eBay", "Discogs", or "" for a receipt with no order."""
        if self.ebay_orders:
            return "eBay"
        if self.discogs_orders:
            return "Discogs"
        return ""

    def where_sold(self):
        """Where it sold, for people: the Event of an in-person sale, else marketplace()."""
        if self.event is not None:
            return self.event.name
        return self.marketplace()

    def order_receipts(self):
        """
        How many Sales Receipts, this one included, are linked to any of its
        eBay orders. More than one when an order of several Units was split
        into a receipt per Unit by hand. eBay's earnings are for the whole
        order and can't be split between them, so those receipts get no
        lines until they're combined (see shipping.combine_receipts).
        """
        from fbc import db

        if not self.ebay_orders:
            return 0
        return (
            db.session.query(sales_receipt_ebay_order.c.sales_receipt_id)
            .filter(sales_receipt_ebay_order.c.ebay_order_id.in_(self.order_ids()))
            .distinct()
            .count()
        )

    def unit_share(self, unit, amount):
        """`unit`'s part of `amount`, one of this receipt's prices."""
        from fbc import db
        from fbc.models.inventory import Unit

        units = db.session.query(Unit).filter_by(sales_receipt_id=self.id).all()
        if len(units) <= 1:
            return amount
        weights = unit_weights(
            [(u.id, u.ebay_listing_id, u.sold_price, u.retail_price) for u in units],
            item_prices(self.ebay_orders),
            {u.ebay_listing_id: u.ebay_listing.price for u in units if u.ebay_listing},
        )
        return unit_share(amount, unit.id, weights, len(units))

    def lines_total(self):
        return round(sum(line.amount for line in self.lines), 2)

    def set_lines(self, lines):
        """
        Replace the lines with `lines` (dicts of SalesReceiptLine's columns,
        as shipping.order_earnings gives them), then balance them.
        """
        self.lines = [SalesReceiptLine(**line) for line in lines]
        self.balance_lines()

    def payment_fee(self):
        """
        The payment fee for this sale: the override, else the method's own
        percent and fixed amount on Sold Price. 0 with no method.
        """
        if self.payment_fee_override is not None:
            return round(self.payment_fee_override, 2)
        if self.payment_method is None:
            return 0.0
        return round(self.payment_method.fee_for(self.sold_price), 2)

    @staticmethod
    def _own_sale_line(line):
        """`line` if it's the sale line apply_payment_fee adds, else None."""
        plain = line.kind == "SALE" and line.label == "Sale"
        return line if plain and not line.transaction_id else None

    def apply_payment_fee(self):
        """
        Save payment_fee() as a fee line, and move Net Sold by what it
        changed since the last time, so Net Sold, typed in before the fee, is
        right the first time and stays right when the method or fee is
        edited. A fee of 0 leaves no line. A receipt with no lines gets a
        sale line first, so the lines still add up to Net Sold.
        """
        old = -sum(line.amount for line in self.lines if line.kind == PAYMENT_FEE)
        new = self.payment_fee()
        self.lines = [line for line in self.lines if line.kind != PAYMENT_FEE]
        if new:
            if not self.lines and self.sold_price is not None:
                self.lines.append(
                    SalesReceiptLine(kind="SALE", label="Sale", amount=self.sold_price)
                )
            self.lines.append(
                SalesReceiptLine(kind=PAYMENT_FEE, label=PAYMENT_FEE_LABEL, amount=-new)
            )
        elif all(
            line.kind == MANUAL or line is self._own_sale_line(line)
            for line in self.lines
        ):
            # Only what we added for the fee is left, so go back to none.
            self.lines = []
        if round(old, 2) != new:
            base = self.net_sold if self.net_sold is not None else self.sold_price
            if base is not None:
                self.net_sold = round(base + old - new, 2)
        self.balance_lines()

    def balance_lines(self):
        """
        Keep the lines adding up to Net Sold: drop any manual adjustment, and
        add one for whatever difference is left. A receipt with no other
        lines is left with none, as its fees aren't broken down at all.
        Returns the adjustment, or None.
        """
        self.lines = [line for line in self.lines if line.kind != MANUAL]
        if not self.lines or self.net_sold is None:
            return None
        difference = round(self.net_sold - self.lines_total(), 2)
        if not difference:
            return None
        adjustment = SalesReceiptLine(
            kind=MANUAL, label=MANUAL_LABEL, amount=difference
        )
        self.lines.append(adjustment)
        return adjustment

    def __unicode__(self):
        return self.__repr__()

    def __repr__(self):
        ret = str(self.date)
        orders = self.ebay_orders or self.discogs_orders
        if self.event is not None:
            ret = ret + " [" + self.event.name[:45] + "] "
        elif orders:
            first = orders[0]
            title = first.title if self.ebay_orders else first.fmt_title()
            ret = ret + " [" + first.order_id + "|" + (title or "")[:45]
            if len(orders) > 1:
                ret = ret + " +" + str(len(orders) - 1) + " more"
            ret = ret + "] "
        ret = ret + " $" + f"{self.sold_price:.2f}" + "/$" + f"{self.net_sold:.2f}"
        return ret

    @renders("sold_price")
    def fmt_sold_price(self):
        return "$" + f"{self.sold_price:.2f}"

    @renders("net_sold")
    def fmt_net_sold(self):
        return "$" + f"{self.net_sold:.2f}"

    def fmt_ebay_order(self, markup=True):
        ret = "<br>".join(
            '<a href="https://www.ebay.com/mesh/ord/details?orderid='
            + order.order_id
            + '">eBay:Order&nbsp;$'
            + f"{order.price:.2f}"
            + "</a>"
            for order in self.ebay_orders
        )
        if markup:
            return Markup(ret)
        else:
            return ret

    def fmt_discogs_order(self, markup=True):
        ret = "<br>".join(
            '<a href="https://www.discogs.com/sell/order/'
            + order.order_id
            + '">Discogs:Order&nbsp;'
            + order.fmt_total()
            + "</a>"
            for order in self.discogs_orders
        )
        if markup:
            return Markup(ret)
        else:
            return ret

    def link_column(self, markup=True):
        parts = [self.fmt_ebay_order(False), self.fmt_discogs_order(False)]
        if self.event is not None:
            parts.append(Markup.escape(self.event.name))
        ret = "<br>".join(str(part) for part in parts if part)
        if markup:
            return Markup(ret)
        else:
            return ret


class SalesReceiptLine(Model):
    """
    One part of a Sales Receipt's earnings: an eBay transaction on its order
    (the sale, a shipping label, a refund...), one of the fees eBay took out
    of the sale, or a manual adjustment. Credits are above 0. A receipt's
    lines add up to its Net Sold.
    """

    __tablename__ = "sales_receipt_line"
    id = Column(Integer, primary_key=True, autoincrement=True)
    sales_receipt_id = Column(
        Integer,
        ForeignKey("sales_receipt.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sales_receipt = relationship("SalesReceipt", back_populates="lines")
    kind = Column(String(20), nullable=False)
    # eBay's feeType, for a fee in the sale or a charge of its own.
    fee_type = Column(String(50))
    label = Column(String(100), nullable=False)
    amount = Column(Float, nullable=False)
    # Not a foreign key: once a receipt covers several orders (#53), a line
    # can come from an order fbc hasn't synced.
    ebay_order_id = Column(String(20))
    # eBay doesn't say how long these get; a dispute hold's release is
    # DISPUTE_HOLD_REVERSE-<id>-<id>, 42 characters.
    transaction_id = Column(String(100))
    transaction_date = Column(DateTime)

    def category(self):
        return line_category(self.kind, self.fee_type)

    def fmt_amount(self):
        return fmt_money(self.amount)

    def __repr__(self):
        return self.label + " " + self.fmt_amount()


def earnings_totals(start=None, end=None, other_items=False):
    """
    Sales Receipts' earnings totalled for the receipts dated from `start` to
    `end` (dates, both included; None for no limit), for reports. Returns a
    dict with:
      receipts         how many
      gross, net       their Sold Price and Net Sold
      one key per CATEGORY_LABELS, the lines' total; fees and charges are
                       below 0
      not_broken_down  gross less net for the receipts with no lines, whose
                       fees, labels and refunds can't be told apart
    The categories and not_broken_down add up to net, apart from receipts
    with lines whose sale isn't Sold Price (shipping charged, or taxes).
    Other Items' receipts are left out, as they are of every record figure
    (see fbc/models/other.py); `other_items=True` counts only those instead.
    """
    from sqlalchemy import func

    from fbc import db
    from fbc.models.other import receipt_ids

    others = receipt_ids()

    def in_period(query):
        query = query.filter(
            SalesReceipt.id.in_(others)
            if other_items
            else SalesReceipt.id.notin_(others)
        )
        if start is not None:
            query = query.filter(SalesReceipt.date >= start)
        if end is not None:
            query = query.filter(SalesReceipt.date <= end)
        return query

    totals = {"receipts": 0, "gross": 0.0, "net": 0.0, "not_broken_down": 0.0}
    totals.update({category: 0.0 for category in CATEGORY_LABELS})
    broken_down = {
        receipt_id
        for (receipt_id,) in in_period(
            db.session.query(SalesReceiptLine.sales_receipt_id)
            .join(SalesReceipt)
            .distinct()
        )
    }
    for receipt_id, gross, net in in_period(
        db.session.query(
            SalesReceipt.id, SalesReceipt.sold_price, SalesReceipt.net_sold
        )
    ):
        totals["receipts"] += 1
        totals["gross"] += gross or 0
        totals["net"] += net or 0
        if receipt_id not in broken_down:
            totals["not_broken_down"] += (gross or 0) - (net or 0)
    for kind, fee_type, amount in in_period(
        db.session.query(
            SalesReceiptLine.kind,
            SalesReceiptLine.fee_type,
            func.sum(SalesReceiptLine.amount),
        )
        .join(SalesReceipt)
        .group_by(SalesReceiptLine.kind, SalesReceiptLine.fee_type)
    ):
        totals[line_category(kind, fee_type)] += amount or 0
    return {
        key: round(value, 2) if isinstance(value, float) else value
        for key, value in totals.items()
    }


# ListingEnd.status
ENDED = "ended"
FAILED = "failed"


class ListingEnd(Model):
    """
    One time fbc ended (or tried to end) a Unit's listing on one marketplace
    because the Unit sold on the other (see fbc/sync/ending.py). A row is
    kept per listing: a failed end is tried again after each orders sync and
    its row updated, so a failure that is still open is the one to look at.
    """

    __tablename__ = "listing_end"
    id = Column(Integer, primary_key=True, autoincrement=True)
    unit_id = Column(Integer, ForeignKey("unit.id"), nullable=False, index=True)
    unit = relationship("Unit")
    # "eBay", "Discogs" or "In person": where it sold. ended_on is "eBay" or
    # "Discogs", where the listing was. For "In person", order_id is the
    # Sales Receipt's id.
    sold_on = Column(String(10), nullable=False)
    ended_on = Column(String(10), nullable=False)
    # The eBay item ID or Discogs listing ID of what was ended.
    listing_ref = Column(String(30), nullable=False, index=True)
    # The order that sold the Unit.
    order_id = Column(String(30))
    status = Column(String(10), nullable=False, index=True)
    # What happened, in words for the owner.
    message = Column(String(255))
    # UTC. `created` is the first try, `updated` the latest.
    created = Column(DateTime, nullable=False)
    updated = Column(DateTime, nullable=False)

    def __repr__(self):
        return self.ended_on + " " + self.listing_ref + ": " + (self.status or "")

    def fmt_listing(self):
        if self.ended_on == "eBay":
            return Markup(
                '<a href="https://www.ebay.com/itm/{0}" target="_blank"'
                ' rel="noopener">eBay {0}</a>'
            ).format(self.listing_ref)
        return Markup(
            '<a href="https://www.discogs.com/sell/item/{0}" target="_blank"'
            ' rel="noopener">Discogs {0}</a>'
        ).format(self.listing_ref)

    def fmt_order(self):
        if self.sold_on == "In person":
            return "In person, receipt " + (self.order_id or "?")
        return (self.sold_on + " " + (self.order_id or "")).strip()
