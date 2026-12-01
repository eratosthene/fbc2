"""
Every call to eBay's REST APIs that reads orders, and the only module that
knows their addresses, headers and paging (#287). The rest of fbc asks for
what it wants by name and gets plain dicts and lists back; it never sees a
response, a page or a status code. If eBay publishes an SDK for these APIs
and we move to it, only this module changes.

It does no more than that: it doesn't model eBay's data. A reply's JSON
comes back as eBay sent it, and the module that saves it (`orders.py`) reads
the parts it needs.

Every call gets its OAuth token from `oauth.oauth_token`, so dev mode refuses
it, and raises `oauth.OAuthError` when fbc isn't connected to eBay. Any other
failure raises `EbayError` with a message fit to show.
"""

import logging
from urllib.parse import quote

from fbc.ebay import oauth

logger = logging.getLogger()

# eBay's docs name apiz.ebay.com, but on the live account that host answers
# every Fulfillment request with 404 "Resource not found" (2002), and
# api.ebay.com answers them (checked 2026-12-01). The Finances API is the
# other way round: it needs apiz (see finances.py).
FULFILLMENT_URL = "https://api.ebay.com/sell/fulfillment/v1"

# The Account API is on api.ebay.com too; apiz.ebay.com answers it with 404
# (2002). Checked against the live account on 2026-12-01 (see #287).
ACCOUNT_URL = "https://api.ebay.com/sell/account/v1"

# getOrders gives up to 200 orders a page.
ORDERS_PAGE = 200

# A stop for a reply that never says it's the last page.
MAX_PAGES = 100

TIMEOUT = 60


class EbayError(Exception):
    pass


def _get(scope, url, params, what):
    """
    The JSON of a GET, or an EbayError saying what failed ("Reading orders").
    `params` is a dict, or None; a query already in `url` is sent as it is.
    """
    import requests

    token = oauth.oauth_token(scope)
    try:
        r = requests.get(
            url,
            headers={
                "Authorization": "Bearer " + token,
                "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
            },
            params=params,
            timeout=TIMEOUT,
        )
    except requests.RequestException as e:
        logger.error(e)
        raise EbayError("Couldn't reach eBay. " + what + " failed: " + str(e))
    if r.status_code == 200:
        try:
            return r.json()
        except ValueError:
            raise EbayError(what + ": eBay sent a reply that isn't JSON.")
    if r.status_code == 401:
        # The token may have been revoked; mint a fresh one next time.
        oauth.forget_access_token(scope)
    if r.status_code == 429:
        raise EbayError("eBay says too many requests. " + what + " failed; try later.")
    raise EbayError(
        what + " (HTTP " + str(r.status_code) + "): " + "; ".join(oauth._rest_errors(r))
    )


def _time(when):
    """A datetime (UTC, naive) in the form eBay's filters take."""
    return when.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def get_orders(created_from):
    """
    Every order created since the datetime `created_from` (UTC, naive), as
    eBay's Fulfillment API sends them (its `Order`: orderId, creationDate,
    buyer, lineItems, pricingSummary...), reading page after page. Nothing is
    filtered: paid and unpaid, cancelled or not.

    The filter has no end time: eBay's docs allow an open end, and say an end
    in the future is refused. The query is written out as eBay's example has
    it, with only [ and ] percent-encoded, which is the form that was checked
    against the live account.
    """
    orders = []
    offset = 0
    for _ in range(MAX_PAGES):
        query = (
            "filter=creationdate:%5B"
            + _time(created_from)
            + "..%5D&limit="
            + str(ORDERS_PAGE)
            + "&offset="
            + str(offset)
        )
        body = _get(
            oauth.FULFILLMENT_SCOPE,
            FULFILLMENT_URL + "/order?" + query,
            None,
            "Reading orders",
        )
        page = body.get("orders") or []
        orders.extend(page)
        offset += len(page)
        if not page or not body.get("next"):
            return orders
    raise EbayError("Reading orders: eBay kept sending more pages.")


def get_shipping_fulfillments(order_id):
    """
    The shipping fulfillments of one order (each has shipmentTrackingNumber
    and shippingCarrierCode once the seller has shipped it), as a list. Empty
    when nothing has shipped.
    """
    body = _get(
        oauth.FULFILLMENT_SCOPE,
        FULFILLMENT_URL
        + "/order/"
        + quote(order_id, safe="")
        + "/shipping_fulfillment",
        None,
        "Reading shipping for order " + order_id,
    )
    return body.get("fulfillments") or []


def get_business_policies():
    """
    The seller's business policies on eBay US, as eBay's Account API sends
    them: {"shipping": [...], "return": [...], "payment": [...]}, each a list
    of policies. A shipping (fulfillment) policy has fulfillmentPolicyId and
    name, a return policy returnPolicyId and name, a payment policy
    paymentPolicyId and name. An empty list when the account has none.
    """
    kinds = (
        ("shipping", "fulfillment_policy", "fulfillmentPolicies"),
        ("return", "return_policy", "returnPolicies"),
        ("payment", "payment_policy", "paymentPolicies"),
    )
    found = {}
    for kind, path, key in kinds:
        body = _get(
            oauth.ACCOUNT_SCOPE,
            ACCOUNT_URL + "/" + path,
            {"marketplace_id": "EBAY_US"},
            "Reading " + kind + " policies",
        )
        found[kind] = body.get(key) or []
    return found
