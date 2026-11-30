"""
Send a Unit's current pictures to its live eBay listing, and nothing else.

A listing keeps the pictures it was published with. This uploads the Unit's
pictures as a Draft does, then sets them with ReviseFixedPriceItem, so the
title, price and description stay as they are. eBay's own refusals (a listing
that has ended, or one it won't let you change) come back as the errors.

Everything goes through api._call(), and so through api.trading(): in dev mode
it refuses, and nothing reaches eBay. The checks here say so first.
"""

from fbc.core import devmode
from fbc.ebay import api, pictures
from fbc.pictures import store


def _refusal(unit, listing):
    """Why this Unit's pictures can't be revised on eBay, or None."""
    if listing is None:
        return "This Unit has no eBay listing."
    if unit.sold:
        return "This Unit is sold."
    if listing.ended:
        return "The eBay listing " + listing.item_id + " has ended."
    if listing.pick_from_box_id:
        return "The eBay listing " + listing.item_id + " is a mystery box."
    if not store.for_unit(unit):
        return "This Unit has no pictures to send."
    return None


def listing_of(unit):
    from fbc import db
    from fbc.models.ebay import EbayListing

    if not unit.ebay_listing_id:
        return None
    return db.session.get(EbayListing, unit.ebay_listing_id)


def preview(unit):
    """
    What revising would change: a dict with `listing`, `refusal` (why it can't
    be done, or None), `now` (how many pictures eBay shows), `after` (how many
    it will), `errors` (why eBay couldn't be asked) and `same` (eBay already
    has these pictures, in this order, as far as fbc knows).
    """
    listing = listing_of(unit)
    ret = {
        "listing": listing,
        "refusal": _refusal(unit, listing),
        "now": None,
        "after": len(store.for_unit(unit)),
        "errors": [],
        "same": False,
    }
    if ret["refusal"]:
        return ret
    if devmode.on():
        ret["errors"].append(devmode.message("asking eBay about its pictures"))
        return ret
    urls, errors = api.item_pictures(listing.item_id)
    ret["errors"] = errors
    if not errors:
        ret["now"] = len(urls)
        mine = [p.ebay_url for p in store.for_unit(unit)]
        ret["same"] = bool(urls) and urls == mine
    return ret


def revise(unit):
    """
    Upload what eBay doesn't have, then set the listing's pictures to the
    Unit's, in order. Returns (done, messages): done is True when eBay took
    the change, and the messages are its errors or warnings.
    """
    listing = listing_of(unit)
    refusal = _refusal(unit, listing)
    if refusal:
        return False, [refusal]
    if devmode.on():
        return False, [devmode.message("changing listings on eBay")]
    stored = store.for_unit(unit)
    uploaded = pictures.upload_missing(stored)
    if uploaded["errors"]:
        return False, uploaded["errors"]
    urls = [p.ebay_url for p in stored]
    if not all(urls):
        return False, ["eBay didn't give an address for every picture."]
    resp, summary = api._call(
        "ReviseFixedPriceItem",
        {
            "Item": {
                "ItemID": listing.item_id,
                "PictureDetails": {"PictureURL": urls},
            }
        },
    )
    if resp is None and not summary["errors"]:
        summary["errors"].append("no response")
    if summary["errors"]:
        return False, summary["errors"]
    return True, uploaded["warnings"] + summary["warnings"]
