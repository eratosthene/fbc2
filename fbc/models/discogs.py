import logging
from flask_appbuilder import Model
from flask_appbuilder.models.decorators import renders
from markupsafe import Markup
from flask import url_for
from sqlalchemy import (
    Column,
    Integer,
    String,
    ForeignKey,
    Date,
    DateTime,
    Text,
    BigInteger,
    Boolean,
    Float,
    false,
)
from sqlalchemy import func, select
from sqlalchemy import event, inspect as sa_inspect
from sqlalchemy.orm import Session, relationship
import re
import json

from fbc.core import localtime
from fbc.models.inventory import PurchaseLot, Unit, unit_artist
from fbc.discogs.naming import collection_field_ids, pressing_for, unit_name

logger = logging.getLogger()


class Artist(Model):
    __tablename__ = "artist"
    artist_id = Column(Integer, primary_key=True, unique=True)
    name = Column(String(100), nullable=False)
    sort_name = Column(String(100))

    def __unicode__(self):
        if self.sort_name:
            return self.sort_name
        else:
            return self.name

    def __repr__(self):
        if self.sort_name:
            return self.sort_name
        else:
            return self.name


class Genre(Model):
    __tablename__ = "genre"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)

    def __unicode__(self):
        return self.name

    def __repr__(self):
        return self.name


class Style(Model):
    __tablename__ = "style"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)

    def __unicode__(self):
        return self.name

    def __repr__(self):
        return self.name


class Folder(Model):
    __tablename__ = "folder"
    folder_id = Column(Integer, primary_key=True, unique=True)
    name = Column(String(100), nullable=False)

    def __unicode__(self):
        return self.name

    def __repr__(self):
        return self.name


class DiscogsInstance(Model):
    __tablename__ = "discogs_instance"
    instance_id = Column(BigInteger, primary_key=True, unique=True)

    def __unicode__(self):
        return str(self.instance_id)

    def __repr__(self):
        return str(self.instance_id)


class DiscogsRelease(Model):
    __tablename__ = "discogs_release"

    from fbc import db

    assoc_artist_discogs_release = db.Table(
        "artist_discogs_release",
        Model.metadata,
        Column("id", Integer, primary_key=True),
        Column("artist_id", Integer, ForeignKey("artist.artist_id")),
        Column("release_id", Integer, ForeignKey("discogs_release.release_id")),
        keep_existing=True,
    )
    assoc_genre_discogs_release = db.Table(
        "genre_discogs_release",
        Model.metadata,
        Column("id", Integer, primary_key=True),
        Column("genre_id", Integer, ForeignKey("genre.id")),
        Column("release_id", Integer, ForeignKey("discogs_release.release_id")),
        keep_existing=True,
    )
    assoc_style_discogs_release = db.Table(
        "style_discogs_release",
        Model.metadata,
        Column("id", Integer, primary_key=True),
        Column("style_id", Integer, ForeignKey("style.id")),
        Column("release_id", Integer, ForeignKey("discogs_release.release_id")),
        keep_existing=True,
    )
    assoc_discogs_instance_discogs_release = db.Table(
        "discogs_instance_discogs_release",
        Model.metadata,
        Column("id", Integer, primary_key=True),
        Column(
            "instance_id",
            BigInteger,
            ForeignKey("discogs_instance.instance_id", ondelete="CASCADE"),
        ),
        Column("release_id", Integer, ForeignKey("discogs_release.release_id")),
        keep_existing=True,
    )

    release_id = Column(Integer, primary_key=True, unique=True)
    title = Column(String(200), nullable=False, index=True)
    artists = relationship(
        "Artist",
        secondary=assoc_artist_discogs_release,
        backref="discogs_release",
        lazy="selectin",
    )
    year = Column(Integer)
    genres = relationship(
        "Genre", secondary=assoc_genre_discogs_release, backref="discogs_release"
    )
    styles = relationship(
        "Style", secondary=assoc_style_discogs_release, backref="discogs_release"
    )
    master_id = Column(Integer)
    master_year = Column(Integer)
    formats = Column(Text)
    labels = Column(Text)
    # JSON: the composer, conductor and orchestra credits (fbc.ebay.credits).
    # NULL until the release has been read from Discogs for them.
    credits = Column(Text)
    country = Column(String(50))
    discogs_instances = relationship(
        "DiscogsInstance",
        secondary=assoc_discogs_instance_discogs_release,
        backref="discogs_release",
    )
    released = Column(String(20))
    notes = Column(Text)
    folder_id = Column(Integer, ForeignKey("folder.folder_id"))
    folder = relationship("Folder")
    date_added = Column(Date)

    def artist_rep(self):
        num = 0
        ret = ""
        for artist in self.artists:
            if num:
                ret = ret + " / "
            ret = ret + str(artist)
            num = num + 1
        return ret

    def __unicode__(self):
        return self.artist_rep() + " - " + self.title + " (" + str(self.year) + ")"

    def __repr__(self):
        return self.artist_rep() + " - " + self.title + " (" + str(self.year) + ")"

    def release_show(self, markup=True):
        s = (
            '<a href="https://www.discogs.com/release/'
            + str(self.release_id)
            + '">D:Release</a>'
        )
        if markup:
            return Markup(s)
        else:
            return s

    def master_show(self, markup=True):
        s = (
            '<a href="https://www.discogs.com/master/'
            + str(self.master_id)
            + '">D:Master</a>'
        )
        if markup:
            return Markup(s)
        else:
            return s

    def discogs_master_key(self):
        """
        The value stored in Unit.discogs_master for this release: the master
        id, or the release id prefixed with "r" when there is no master.
        """
        if self.master_id and self.master_id > 0:
            return str(self.master_id)
        return "r" + str(self.release_id)

    def filter_master(self, markup=True):
        s = (
            '<a href="'
            + url_for(
                "UnitModelView.list", _flt_3_discogs_master=self.discogs_master_key()
            )
            + '">Filter:Master</a>'
        )
        if markup:
            return Markup(s)
        else:
            return s

    def unit_list(self, markup=True):
        s = (
            '<a href="'
            + url_for("UnitModelView.list", _flt_0_discogs_release=str(self.release_id))
            + '">List Units</a>'
        )
        if markup:
            return Markup(s)
        else:
            return s

    def unit_add(self, instance_id, markup=True):
        # The collection's Media and Sleeve Condition are grades like "Very
        # Good Plus (VG+)". Its Dust Jacket Condition is free text, so it
        # becomes the Dust Jacket Note. The field ids are the owner's own.
        ids = collection_field_ids()
        values = {}
        for d in json.loads(self.notes):
            values[d["field_id"]] = d["value"]
        grades = {}
        for key, name in (("media", "record_grade"), ("sleeve", "sleeve_grade")):
            m = re.search(r".*\((.*)\)", values.get(ids[key]) or "")
            if m:
                grades[name] = m.group(1)
        jacket = (values.get(ids["dust_jacket"]) or "").strip()
        if jacket:
            grades["dust_jacket_note"] = jacket[:300]
        from fbc.models.inventory import Unit

        discogs_master = self.discogs_master_key()
        params = {
            "name": unit_name(self),
            "pressing": pressing_for(self),
            "unit_type": '12" LP',
            **grades,
            "discogs_release": self.release_id,
            "discogs_instance": instance_id,
            "discogs_master": discogs_master,
        }
        if self.artists:
            params["artists"] = [a.artist_id for a in self.artists]
        avg_price = Unit.average_sold_price(discogs_master)
        if avg_price is not None:
            params["retail_price"] = f"{avg_price:.2f}"
        s = (
            '<a href="'
            + url_for("UnitModelView.add", **params)
            + '">Add Unit</a><br><span style="font-size:75%">('
            + str(instance_id)
            + ")</span>"
        )
        if markup:
            return Markup(s)
        else:
            return s

    def link_column(self):
        ret = self.release_show(False) + "<br>"
        ret += self.master_show(False) + "<br>"
        ret += self.filter_master(False) + "<br>"
        ret += self.unit_list(False) + "<br>"
        for discogs_instance in self.discogs_instances:
            ret += self.unit_add(discogs_instance.instance_id, False) + "<br>"
        return Markup(ret)

    @renders("purchase_lot_date")
    def purchase_lot(self):
        from fbc import db

        ret = ""
        unit = db.session.query(Unit).filter_by(discogs_release=self).first()
        # A unit with no lot (or whose lot no longer exists) shows an empty cell.
        if unit and unit.purchase_lot:
            ret = unit.purchase_lot.name
        return Markup(ret)


class DiscogsOAuthToken(Model):
    """
    An OAuth access token and secret from Connect Discogs. Discogs's tokens
    don't expire; the newest row is the one used.
    """

    __tablename__ = "discogs_oauth_token"
    id = Column(Integer, primary_key=True, autoincrement=True)
    token = Column(Text, nullable=False)
    secret = Column(Text, nullable=False)
    username = Column(String(100))
    created = Column(DateTime)

    def __repr__(self):
        return "DiscogsOAuthToken " + str(self.id)


DRAFT = "Draft"
FOR_SALE = "For Sale"
# A Unit with a listing in either state can't be listed again.
OPEN_STATUSES = (DRAFT, FOR_SALE)


class DiscogsListing(Model):
    """
    One item in the seller inventory on the Discogs Marketplace, as the
    Discogs listings sync last read it (fbc/sync/jobs.py). The sync only reads:
    nothing here is ever sent back to Discogs.
    """

    __tablename__ = "discogs_listing"
    # Not an autoincrement: Discogs gives the ID. It's a BigInteger because
    # Discogs's IDs keep growing.
    listing_id = Column(BigInteger, primary_key=True, autoincrement=False)
    # Not a foreign key: a listing made by hand can be of a release that
    # isn't in the collection, so it isn't a DiscogsRelease.
    release_id = Column(Integer, index=True)
    release = relationship(
        "DiscogsRelease",
        primaryjoin="foreign(DiscogsListing.release_id) == DiscogsRelease.release_id",
        viewonly=True,
    )
    # Discogs's own description of the release, "Artist - Title".
    title = Column(String(255))
    # The Unit named by external_id ("fbc-<unit id>"), when there is one.
    unit_id = Column(Integer, ForeignKey("unit.id"), index=True)
    unit = relationship("Unit")
    price = Column(Float)
    currency = Column(String(3))
    condition = Column(String(30))
    sleeve_condition = Column(String(30))
    # Discogs's word: For Sale, Draft, Expired, Sold and so on. Only For Sale
    # is on the Marketplace; see is_for_sale.
    status = Column(String(20), index=True)
    # UTC, as Discogs sends it.
    posted = Column(DateTime)
    url = Column(String(255))
    # Shown on Discogs as the seller's private comments. fbc writes the
    # Unit's "fbc-<id>" there; a listing made by hand can have anything.
    external_id = Column(String(255))
    location = Column(String(255))
    # The listings sync sets these. last_seen is the UTC start of the last
    # sync that found the listing in the inventory. A listing that has left
    # the inventory (deleted on Discogs), or whose status is Sold or another one
    # it can't come back from, is marked ended, as eBay Listings are; see fbc/discogs/saving.py mark_ended_discogs_listings.
    last_seen = Column(DateTime)
    ended = Column(
        Boolean, nullable=False, default=False, server_default=false(), index=True
    )

    def __unicode__(self):
        return self.__repr__()

    def __repr__(self):
        return str(self.listing_id) + ": " + (self.title or "")

    @classmethod
    def open_for(cls, unit):
        """The Unit's listing that is a Draft or For Sale, or None."""
        from fbc import db

        return (
            db.session.query(cls)
            .filter(
                cls.unit_id == unit.id,
                cls.ended.is_(False),
                cls.status.in_(OPEN_STATUSES),
            )
            .first()
        )

    def is_for_sale(self):
        """Live on the Marketplace now, as of the last sync."""
        return not self.ended and self.status == "For Sale"

    @renders("price")
    def fmt_price(self):
        if self.price is None:
            return ""
        return ("$" if self.currency in (None, "USD") else self.currency + " ") + (
            f"{self.price:.2f}"
        )

    def fmt_url(self):
        if not (self.url or "").startswith("https://"):
            return ""
        return Markup('<a href="{}" target="_blank" rel="noopener">Listing</a>').format(
            self.url
        )


class DiscogsOrder(Model):
    """
    An order on the Discogs Marketplace, as the Discogs orders sync last read
    it (fbc/sync/jobs.py). The sync only reads: nothing here is sent back to
    Discogs, and the order's status is Discogs's own.

    Discogs gives the order's fee (its selling fee) and total (items, shipping
    and any tax the buyer paid) but not the payment processing fee, so the
    earnings can't be worked out from here alone.
    """

    __tablename__ = "discogs_order"
    # Discogs's own ID, like "1-1234567".
    order_id = Column(String(30), primary_key=True, autoincrement=False)
    # UTC, as Discogs sends it.
    created_time = Column(DateTime, index=True)
    last_activity = Column(DateTime)
    # Discogs's word: New Order, Invoice Sent, Payment Received, Shipped,
    # Cancelled (Non-Paying Buyer) and so on.
    status = Column(String(60), index=True)
    buyer = Column(String(60))
    # What the buyer paid for shipping.
    shipping = Column(Float)
    shipping_method = Column(String(100))
    # From Discogs once a tracking number is on the order (set on its site, or
    # by Pirate Ship or Discogs's own labels). fbc only reads them. The URL is
    # Discogs's own link to the carrier's page.
    shipping_carrier = Column(String(40))
    tracking_number = Column(String(40))
    tracking_url = Column(String(255))
    # Discogs's selling fee, which it takes from the seller.
    fee = Column(Float)
    # Items plus shipping (and tax), as Discogs works it out.
    total = Column(Float)
    currency = Column(String(3))
    # Hidden from the list by default; see fbc/sales/archive.py.
    archived = Column(
        Boolean, nullable=False, default=False, server_default=false(), index=True
    )
    items = relationship(
        "DiscogsOrderItem",
        back_populates="discogs_order",
        cascade="all, delete-orphan",
        order_by="DiscogsOrderItem.id",
    )
    sales_receipts = relationship(
        "SalesReceipt",
        secondary="sales_receipt_discogs_order",
        back_populates="discogs_orders",
    )

    def __unicode__(self):
        return self.__repr__()

    def __repr__(self):
        ret = localtime.fmt_date(self.created_time) + " " + self.order_id
        title = self.fmt_title()
        if title:
            ret = ret + " [" + title[:45] + "]"
        return ret + ": " + (self.buyer or "") + " " + self.fmt_total()

    def _money(self, amount):
        if amount is None:
            return ""
        return ("$" if self.currency in (None, "USD") else self.currency + " ") + (
            f"{amount:.2f}"
        )

    @renders("total")
    def fmt_total(self):
        return self._money(self.total)

    @renders("fee")
    def fmt_fee(self):
        return self._money(self.fee)

    def fmt_shipping(self):
        return self._money(self.shipping)

    def fmt_title(self):
        """The first item's title, and how many more there are."""
        if not self.items:
            return ""
        title = self.items[0].title or ""
        if len(self.items) > 1:
            title += " (+%d more)" % (len(self.items) - 1)
        return title

    def fmt_tracking(self):
        """The carrier and tracking number, linked to the carrier's page."""
        from markupsafe import escape

        if not self.tracking_number:
            return ""
        text = escape(
            ((self.shipping_carrier or "") + " " + self.tracking_number).strip()
        )
        # The link is only used if it is a web address.
        if not (self.tracking_url or "").startswith(("https://", "http://")):
            return text
        return Markup('<a href="{}" target="_blank" rel="noopener">{}</a>').format(
            self.tracking_url, text
        )

    def is_cancelled(self):
        """Discogs's own words: Cancelled (Non-Paying Buyer) and the like."""
        return (self.status or "").startswith("Cancelled")

    def net(self):
        """What Discogs says the seller is left with: the total less its fee."""
        if self.total is None:
            return None
        return round(self.total - (self.fee or 0), 2)

    def unit_ids(self):
        return [item.unit_id for item in self.items if item.unit_id]

    def add_receipt_url(self):
        """Add SR with this order filled in, for an order shipped by hand."""
        return url_for(
            "SalesReceiptModelView.add",
            sold_price=round(sum(i.price or 0 for i in self.items), 2),
            discogs_orders=self.order_id,
            date=self.created_time.date(),
        )

    def links(self):
        """Its Sales Receipt once it's shipped, and Ship This until then."""
        if self.sales_receipts:
            return Markup(
                '<a href="'
                + url_for(
                    "SalesReceiptModelView.show", pk=str(self.sales_receipts[0].id)
                )
                + '" class="btn btn-default btn-sm">Sales&nbsp;Receipt</a>'
            )
        if self.is_cancelled():
            return ""
        return Markup(
            '<a href="'
            + url_for("DiscogsOrderModelView.ship", pk=self.order_id)
            + '" class="btn btn-primary btn-sm">Ship&nbsp;This</a>'
        )

    def fmt_url(self):
        return Markup(
            '<a href="https://www.discogs.com/sell/order/{0}" target="_blank"'
            ' rel="noopener">{0}</a>'
        ).format(self.order_id)


class DiscogsOrderItem(Model):
    """One item on a Discogs order: a listing that was bought."""

    __tablename__ = "discogs_order_item"
    id = Column(Integer, primary_key=True, autoincrement=True)
    discogs_order_id = Column(
        String(30),
        ForeignKey("discogs_order.order_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    discogs_order = relationship("DiscogsOrder", back_populates="items")
    # Not a foreign key: the order sync keeps an item even when its listing
    # isn't in fbc.
    listing_id = Column(BigInteger, index=True)
    release_id = Column(Integer)
    title = Column(String(255))
    price = Column(Float)
    media_condition = Column(String(30))
    sleeve_condition = Column(String(30))
    # The Unit the listing is linked to, when it is.
    unit_id = Column(Integer, ForeignKey("unit.id"), index=True)
    unit = relationship("Unit")

    def __repr__(self):
        return self.title or str(self.listing_id or "")


# What the lists sort their Artists, Genres, Styles and Purchase Lot columns by
# (see DiscogsReleaseModelBaseView.sort_by). Each is worked out in SQL, from
# the row's release. They are plain expressions on the class, not mapped
# columns, so loading a Release doesn't run them and Flask-AppBuilder doesn't
# take them for fields. The first name alphabetically stands for a list of
# several. An Artist is judged by the name the list shows: the sort name when
# there is one.
def _first_of(
    name, target_id, link, link_key, owner, release_id, owner_key="release_id"
):
    """The first `name` alphabetically of what `link` ties to a release."""
    return (
        select(func.min(name))
        .where(target_id == link.c[link_key])
        .where(link.c[owner_key] == release_id)
        .correlate(owner)
        .scalar_subquery()
    )


_artist_name = func.coalesce(func.nullif(Artist.sort_name, ""), Artist.name)
_artists = DiscogsRelease.assoc_artist_discogs_release
_genres = DiscogsRelease.assoc_genre_discogs_release
_styles = DiscogsRelease.assoc_style_discogs_release

for _owner, _release_id, _prefix in (
    (DiscogsRelease, DiscogsRelease.release_id, "first_"),
    # The Units list shows its release's Genres and Styles.
    (Unit, Unit.discogs_release_id, "release_first_"),
):
    setattr(
        _owner,
        _prefix + "artist",
        _first_of(
            _artist_name, Artist.artist_id, _artists, "artist_id", _owner, _release_id
        ),
    )
    setattr(
        _owner,
        _prefix + "genre",
        _first_of(Genre.name, Genre.id, _genres, "genre_id", _owner, _release_id),
    )
    setattr(
        _owner,
        _prefix + "style",
        _first_of(Style.name, Style.id, _styles, "style_id", _owner, _release_id),
    )

# The Units list's Artist column sorts on the Unit's own Artists, which a sold
# Unit keeps (the Release's, above, are gone with the Release).
Unit.first_artist = _first_of(
    _artist_name,
    Artist.artist_id,
    unit_artist,
    "artist_id",
    Unit,
    Unit.id,
    owner_key="unit_id",
)

# The date of the Purchase Lot of the release's first Unit, as the Purchase Lot
# column shows it.
DiscogsRelease.purchase_lot_date = (
    select(PurchaseLot.date)
    .where(
        PurchaseLot.id
        == select(Unit.purchase_lot_id)
        .where(Unit.discogs_release_id == DiscogsRelease.release_id)
        .order_by(Unit.id)
        .limit(1)
        .correlate(DiscogsRelease)
        .scalar_subquery()
    )
    .correlate(DiscogsRelease)
    .scalar_subquery()
)


# A Unit's Artists follow its Release: they are copied when the Unit is linked
# to a Release, and again when that Release's Artists change. Nothing copies
# them back when a Release is forgotten, so a sold Unit keeps its Artists.
# Done as the session flushes, so every way of linking a Unit (the forms,
# Identify, the syncs) is covered without each one remembering to.
def _once(artists):
    """The Artists, each once. A Release can list one twice; a Unit can't."""
    return list(dict.fromkeys(artists))


@event.listens_for(Session, "before_flush")
def _follow_release_artists(session, flush_context, instances):
    def changed(obj, *names):
        state = sa_inspect(obj)
        return any(state.attrs[n].history.has_changes() for n in names)

    for obj in list(session.new) + list(session.dirty):
        if isinstance(obj, Unit) and changed(
            obj, "discogs_release_id", "discogs_release"
        ):
            if changed(obj, "discogs_release"):
                release = obj.discogs_release
            else:
                release = None
                if obj.discogs_release_id:
                    release = session.get(DiscogsRelease, obj.discogs_release_id)
            if release is not None:
                obj.artists = _once(release.artists)
        elif isinstance(obj, DiscogsRelease) and changed(obj, "artists"):
            for unit in session.query(Unit).filter_by(
                discogs_release_id=obj.release_id
            ):
                unit.artists = _once(obj.artists)
