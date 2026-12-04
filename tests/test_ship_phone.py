"""The orders lists and the Ship This pages on a phone (#314). The CSS can't
be run here, so these check the markup it needs and read the stylesheet."""

import re
from pathlib import Path

from test_shipping import _order, client, finances  # noqa: F401 (fixtures)

CSS = (Path(__file__).resolve().parent.parent / "fbc/static/css/fbc.css").read_text()


def test_ship_this_is_a_button_in_the_orders_list(client):  # noqa: F811
    _order()

    html = client.get("/orderstoshipview/list/").get_data(as_text=True)

    assert "orders-table" in html
    assert re.search(
        r'<td data-col="links"><a href="/ebayordermodelview/ship/[^"]+"'
        r' class="btn btn-primary btn-sm">Ship&nbsp;This</a>',
        html,
    )


def test_both_orders_lists_mark_their_table_for_the_phone():
    root = Path(__file__).resolve().parent.parent / "fbc/templates/widgets"
    for name in ("e_o_list.html", "d_o_list.html"):
        assert "orders-table" in (root / name).read_text(), name


def test_the_phone_keeps_the_title_price_and_button_of_an_order():
    start = CSS.index('table.orders-table [data-col="created_time"]')
    block = CSS[start : CSS.index("}", start)]
    for hidden in ("fmt_url", "buyer", "fmt_tracking", "status", "fmt_fee"):
        assert f'[data-col="{hidden}"]' in block
    for kept in ("fmt_title", "fmt_price", "fmt_total", "links"):
        assert f'[data-col="{kept}"]' not in block


def test_the_ship_page_is_laid_out_for_a_phone(client, finances):  # noqa: F811
    order, unit = _order()

    html = client.get("/ebayordermodelview/ship/" + order.order_id).get_data(
        as_text=True
    )

    assert '<div class="ship-page">' in html
    assert 'class="table table-bordered table-condensed ship-table table-stack"' in html
    assert 'data-label="Sold Price"' in html
    # The number keypad, and no sizes written into the page.
    assert 'inputmode="decimal" id="net_sold"' in html
    assert 'style="width: auto"' not in html and 'style="width: 6em"' not in html
    # Ship and Cancel are in the bar that stays at the bottom.
    bar = html[html.index('<div class="ship-actions">') :]
    assert 'value="ship"' in bar and "Cancel" in bar


def test_the_other_pages_have_the_same_layout():
    root = Path(__file__).resolve().parent.parent / "fbc/templates"
    for name in ("discogs_order/ship.html", "ebay_order/ship_other.html"):
        text = (root / name).read_text()
        assert '<div class="ship-page">' in text and "ship-actions" in text, name
        assert 'inputmode="decimal"' in text and "style=" not in text, name
    text = (root / "ebay_order/make_other.html").read_text()
    assert "ship-actions ship-actions-stacked" in text


def test_the_stylesheet_stacks_the_tables_and_sticks_the_buttons():
    assert "table.table-stack > tbody > tr.stack-head { display: none; }" in CSS
    assert 'content: attr(data-label) ": "' in CSS
    assert ".ship-actions { position: sticky; bottom: 0;" in CSS
    assert ".ship-page input.form-control" in CSS and "font-size: 16px" in CSS
