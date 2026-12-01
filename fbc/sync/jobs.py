"""
The Discogs and eBay syncs. Each is one function here, run by both the Sync
buttons (in the background, see fbc.sync.state.start) and the `flask sync` commands
(in the foreground, see fbc.sync.state.run), so the two can't drift apart.

Each records when it last finished successfully (SyncRecord.record_finished), under
the name in its Job, for a scheduler to read with SyncRecord.last_finished.
"""

import datetime
import logging
from collections import namedtuple

from fbc.core import localtime
from fbc.discogs import client as discogs_client
from fbc.core import devmode
from fbc.ebay import client as ebay_client
from fbc.ebay.api import fetch_active_items
from fbc.ebay.oauth import OAuthError
from fbc.discogs.saving import (
    add_discogs_release,
    forget_discogs_instance,
    mark_ended_discogs_listings,
    save_discogs_listing,
    save_discogs_order,
)
from fbc.ebay.sorting import category_in, item_category, sort_listing
from fbc.ebay.listings import (
    add_ebay_listing,
    find_relisted_listing,
    mark_ended_listings,
    relist_ebay_listing,
    save_renewals,
)
from fbc.ebay.orders import add_ebay_order, from_ebay, is_sale, wants_tracking
from fbc.ebay import insertions, traffic
from fbc.sync import ending

logger = logging.getLogger()

# The sync_record names, which are also the job kinds: a button and a command
# with the same kind never run together.
# The sync_record names. models/sync.py can't be imported at module level
# (see the note there), so LISTINGS_SYNC is repeated; a test keeps them equal.
LISTINGS_SYNC = "ebay-listings"
DISCOGS_SYNC = "discogs"
ORDERS_SYNC = "ebay-orders"
DISCOGS_LISTINGS_SYNC = "discogs-listings"
DISCOGS_ORDERS_SYNC = "discogs-orders"
VIEWS_SYNC = "ebay-views"

# How far back a plain Discogs orders sync looks. An order's status changes as
# it is worked through, and the sync refreshes every order it reads.
DISCOGS_ORDER_DAYS = 30

# A Job is what state.start and state.run take: the kind, a title, the function.
Job = namedtuple("Job", "kind title fn")


def _job(kind, title, fn):
    # In dev mode every sync only says that it's off, and finishes as done.
    return Job(kind, title, devmode.skip_sync if devmode.on() else fn)


def discogs_job():
    return _job(DISCOGS_SYNC, "Discogs sync", sync_discogs)


def discogs_listings_job():
    return _job(DISCOGS_LISTINGS_SYNC, "Discogs listings sync", sync_discogs_listings)


def discogs_orders_job(deep=False):
    """`deep` reads every order Discogs has, not just the last 30 days'."""
    if deep:
        title, days = "Discogs orders deep sync", None
    else:
        title, days = "Discogs orders sync", DISCOGS_ORDER_DAYS

    def run():
        sync_discogs_orders(days)

    return _job(DISCOGS_ORDERS_SYNC, title, run)


def ebay_listings_job():
    return _job(LISTINGS_SYNC, "eBay listings sync", sync_ebay_listings)


def ebay_views_job():
    return _job(VIEWS_SYNC, "eBay views sync", sync_ebay_views)


def ebay_orders_job(update=False, deep=False):
    """
    The order syncs share a kind, so only one of them runs at a time. `update`
    refreshes orders fbc already has; `deep` looks back 88 days, not 10.
    """
    if deep:
        title, message = "eBay orders deep sync", "Deep updating eBay orders..."
    elif update:
        title, message = "eBay orders sync", "Updating eBay orders..."
    else:
        title, message = "eBay orders sync", "Adding new eBay orders..."

    def run():
        sync_ebay_orders(update and not deep, 88 if deep else 10, message)

    return _job(ORDERS_SYNC, title, run)


def sync_discogs():
    from fbc import db
    from fbc.models.sync import SyncRecord
    from fbc.models.discogs import DiscogsRelease, DiscogsInstance, Folder

    started = localtime.utcnow()
    logger.info("Updating discogs...")
    account = discogs_client.account()
    for folder in account.collection_folders():
        if folder["id"] > 0:
            res = db.session.query(Folder).filter_by(folder_id=folder["id"]).all()
            if len(res) == 0:
                fdoc = Folder(folder_id=folder["id"], name=folder["name"])
                db.session.add(fdoc)
                db.session.commit()
                db.session.refresh(fdoc)
                logger.info("Added folder " + str(fdoc))
    # Read in full or not at all: an instance missing from a short read would
    # be forgotten below.
    releases = account.collection_items()
    local_releases = db.session.query(DiscogsRelease).all()
    local_instances = db.session.query(DiscogsInstance).all()

    logger.info("Total releases: " + str(len(releases)))
    logger.info("Total local releases: " + str(len(local_releases)))
    remote_instances = {item["instance_id"] for item in releases}
    for item in releases:
        logger.info("Checking discogs: " + str(item["instance_id"]))
        discogs_instance = (
            db.session.query(DiscogsInstance)
            .filter_by(instance_id=item["instance_id"])
            .first()
        )
        if not discogs_instance:
            logger.info("Adding " + str(item["instance_id"]))
            add_discogs_release(item)

    for item in local_instances:
        if item.instance_id not in remote_instances:
            logger.info(
                "Local instance " + str(item.instance_id) + " should be removed"
            )
            forget_discogs_instance(item)
    SyncRecord.record_finished(DISCOGS_SYNC, started)
    logger.info("Discogs sync finished.")


def sync_discogs_listings():
    """
    Read the Discogs Marketplace inventory into DiscogsListings. It only reads
    from Discogs. A listing that's no longer in the inventory is marked ended.
    """
    from fbc.models.sync import SyncRecord

    started = localtime.utcnow()
    logger.info("Updating Discogs listings...")
    # Read in full or not at all (IncompleteRead fails the sync), so nothing
    # is marked ended on a short read.
    items = discogs_client.account().inventory()
    logger.info("Total Discogs listings: " + str(len(items)))
    seen = set()
    unlinked = 0
    for data in items:
        row = save_discogs_listing(data, started)
        seen.add(row.listing_id)
        if row.unit_id is None:
            unlinked += 1
    ended = mark_ended_discogs_listings(seen)
    logger.info("Marked " + str(ended) + " listings as ended.")
    logger.info(str(unlinked) + " listings aren't linked to a Unit.")
    SyncRecord.record_finished(DISCOGS_LISTINGS_SYNC, started)
    logger.info("Discogs listings sync finished.")


def sync_discogs_orders(days=DISCOGS_ORDER_DAYS):
    """
    Read Discogs orders into DiscogsOrders, newest `days` days (all of them if
    `days` is None). It only reads from Discogs. Orders are added and brought
    up to date, never removed.
    """
    from fbc.models.sync import SyncRecord

    started = localtime.utcnow()
    logger.info("Updating Discogs orders...")
    since = None if days is None else started - datetime.timedelta(days=days)
    # Read in full or not at all (IncompleteRead fails the sync).
    orders = discogs_client.account().orders(since)
    logger.info("Total Discogs orders: " + str(len(orders)))
    for data in orders:
        logger.info("Saving Discogs order " + str(data["id"]))
        save_discogs_order(data)
    _end_sold_elsewhere()
    SyncRecord.record_finished(DISCOGS_ORDERS_SYNC, started)
    logger.info("Discogs orders sync finished.")


def _end_sold_elsewhere():
    """
    End listings whose Unit has now sold on the other marketplace. A failure
    here is kept as a task (see fbc/sync/ending.py) and never fails the
    orders sync that has just saved the sale.
    """
    try:
        ended = ending.end_sold_elsewhere()
    except Exception:
        logger.exception("Ending listings sold elsewhere failed")
        return
    for row in ended:
        logger.info(str(row) + " " + (row.message or ""))


def sync_ebay_listings():
    from fbc import db
    from fbc.models.sync import SyncRecord
    from fbc.models.ebay import EbayListing

    # Reads all of eBay's active list or raises, which fails the sync
    # before anything is marked ended.
    previous_sync = SyncRecord.last_finished(SyncRecord.LISTINGS_SYNC)
    started = localtime.utcnow()
    all_items = fetch_active_items()

    # Process every page's items together (rather than page by page) so
    # that a relisted item's old EbayListing -- which by definition has
    # fallen out of eBay's active list entirely -- is matched up with
    # full knowledge of every ItemID eBay is reporting as active right
    # now, not just whatever page happened to contain the new listing.
    local_listings = db.session.query(EbayListing).all()
    logger.info("Total listings: " + str(len(all_items)))
    logger.info("Total local listings: " + str(len(local_listings)))
    remote_item_ids = {item["ItemID"] for item in all_items}
    for item in all_items:
        logger.info("Checking ebay: " + str(item["ItemID"]))
        listing = db.session.get(EbayListing, item["ItemID"])
        if listing is None:
            # Its eBay category sorts it into a record's listing or an Other
            # Item (see fbc/ebay/sorting.py); None if it couldn't be read.
            category = item_category(item)
            old_listing = find_relisted_listing(item, remote_item_ids)
            if old_listing:
                logger.info(
                    "Relisted item detected: "
                    + old_listing.item_id
                    + " -> "
                    + item["ItemID"]
                )
                relist_ebay_listing(old_listing, item, category)
            else:
                logger.info("Adding " + str(item["ItemID"]))
                add_ebay_listing(item, category)
        elif listing.category_id is None and category_in(item):
            # eBay's list carries the category: no GetItem needed.
            sort_listing(listing, category_in(item))
            db.session.commit()
    save_renewals(all_items, started)
    ended = mark_ended_listings(remote_item_ids, previous_sync)
    logger.info("Marked " + str(ended) + " listings as ended.")
    SyncRecord.record_finished(SyncRecord.LISTINGS_SYNC, started)
    logger.info("eBay listings sync finished.")


def _fulfillments(order, local, update):
    """
    The order's shipping fulfillments, to read its tracking, or None when
    there's no need: nothing has shipped, or fbc already has the tracking and
    this isn't an update. A failure to read them is logged and the order is
    saved without tracking; the next sync tries again.
    """
    if not wants_tracking(order):
        return None
    if local is not None and local.tracking_number and not update:
        return None
    try:
        return ebay_client.get_shipping_fulfillments(order["orderId"])
    except ebay_client.EbayError as e:
        logger.error(str(e))
        return None


def _save_orders(update, orders):
    from fbc import db
    from fbc.models.ebay import EbayOrder

    orders = [o for o in orders if is_sale(o)]
    local_orders = db.session.query(EbayOrder).all()
    logger.info("Total orders: " + str(len(orders)))
    logger.info("Total local orders: " + str(len(local_orders)))
    for item in orders:
        order_id = item["orderId"]
        logger.info("Checking ebay: " + str(order_id))
        order = db.session.query(EbayOrder).filter_by(order_id=order_id).first()
        if not order:
            logger.info("Adding " + str(order_id))
            add_ebay_order(from_ebay(item, _fulfillments(item, None, update)))
        elif update or not order.items or not order.tracking_number:
            # Orders synced before fbc kept every item get them now, and
            # an order still without tracking checks whether it has some.
            logger.info("Updating " + str(order_id))
            add_ebay_order(from_ebay(item, _fulfillments(item, order, update)))


def sync_ebay_orders(update, days, message):
    from fbc.models.sync import SyncRecord

    logger.info(message)
    started = localtime.utcnow()
    try:
        # A day on, so an order made while the sync runs is in it.
        current_time = started + datetime.timedelta(days=1)
        start_time = current_time - datetime.timedelta(days=days)
        _save_orders(update, ebay_client.get_orders(start_time, current_time))
    except OAuthError as e:
        logger.error(str(e))
        return
    except ebay_client.EbayError as e:
        logger.error(str(e))
        return
    _end_sold_elsewhere()
    SyncRecord.record_finished(ORDERS_SYNC, started)
    logger.info("eBay orders sync finished.")


def sync_ebay_views():
    """
    Read how many views each listing in the end pool (insertions.end_pool:
    active, with a renewal still due this month) had in the last 30 days, and
    keep it on the listing. It only reads from eBay. A listing eBay has no
    data for keeps its old count, which turns unknown once it is too old. It
    doesn't record finishing if eBay refused, such as before Connect eBay is
    pressed again for the Analytics permission, so the scheduler retries.
    """
    from fbc.models.sync import SyncRecord

    started = localtime.utcnow()
    logger.info("Updating eBay listing views...")
    pool = insertions.end_pool(started)
    ids = [c["listing"].item_id for c in pool]
    logger.info("Listings with a renewal due this month: " + str(len(ids)))
    counts, errors = traffic.views(ids, started)
    saved = traffic.save(counts, started)
    logger.info(
        "Saved views for "
        + str(saved)
        + " listings; eBay had none for "
        + str(len(ids) - len(counts))
        + "."
    )
    if errors:
        for message in errors:
            logger.error(message)
        return
    SyncRecord.record_finished(VIEWS_SYNC, started)
    logger.info("eBay views sync finished.")
