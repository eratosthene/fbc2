"""
The home page as a browser ends up with it: the page, then each group of cards
from /homecards (fbc/sales/index.py), which static/js/home-cards.js asks for
after the page draws. Tests of what a card says use this.
"""

from fbc.sales import cards


def card_fragments(client, keys=None):
    """
    Each card's HTML, one request per group of cards as the script makes them,
    in the order of `keys` (every card by default), joined and with the
    whitespace squeezed.
    """
    keys = keys or [c.key for c in cards.CARDS]
    pieces = {}
    for group in cards.GROUPS:
        group_keys = [k for k in keys if cards.BY_KEY[k].group == group]
        if not group_keys:
            continue
        response = client.get("/homecards?cards=" + ",".join(group_keys))
        assert response.status_code == 200
        text = response.get_data(as_text=True)
        for key in group_keys:
            start = text.index(f'data-card="{key}"')
            end = text.find("<div data-card=", start)
            pieces[key] = text[start : end if end >= 0 else len(text)]
    return " ".join(" ".join(pieces[k] for k in keys if k in pieces).split())


def home_html(client, keys=None):
    """The page's HTML followed by its cards' (as `card_fragments`)."""
    page = client.get("/").get_data(as_text=True)
    return page + "\n" + card_fragments(client, keys)
