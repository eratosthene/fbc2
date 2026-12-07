import datetime

from auth import signed_in_client
from home_page import home_html
import pytest

from fbc import db
from fbc.sales import cards
from fbc.sales.index import MyIndexView
from fbc.models.expenses import Expense
from fbc.models.inventory import PurchaseLot, StorageBox, Unit
from fbc.models.sales import SalesReceipt
from fbc.models.supplies import PurchaseOrder, Supply
from fbc.ebay import oauth


def _lot(name="Lot 1", price=100.0):
    lot = PurchaseLot(name=name, date=datetime.date(2024, 1, 1), price=price)
    db.session.add(lot)
    db.session.commit()
    return lot


def _box(name="Box 1"):
    box = StorageBox(name=name)
    db.session.add(box)
    db.session.commit()
    return box


def _receipt(sold_price, net_sold):
    receipt = SalesReceipt(
        date=datetime.date(2024, 2, 1), sold_price=sold_price, net_sold=net_sold
    )
    db.session.add(receipt)
    db.session.commit()
    return receipt


def _unit(lot, box=None, sold=False, sales_receipt=None, name="Unit"):
    unit = Unit(
        name=name,
        unit_type='12" LP',
        pressing="",
        purchase_lot=lot,
        storage_box=box,
        sold=sold,
        sales_receipt=sales_receipt,
    )
    db.session.add(unit)
    db.session.commit()
    return unit


def _flat(kwargs):
    """The render's kwargs with every shown card's figures merged in."""
    flat = {k: v for k, v in kwargs.items() if k != "cards"}
    # The page gives bare Cards: the figures come from the /homecards request.
    for shown in cards.figures_for(kwargs["cards"]):
        flat.update(shown.figures)
    return flat


def _index_page(view):
    """What the home page view renders, without its sign-in check (the view is
    called directly here, with no one signed in)."""
    return view.index.__wrapped__(view)


def test_index_renders_successfully_with_data(app):
    lot = _lot()
    _unit(lot, sold=False, name="Unsold")
    _unit(lot, sold=True, name="Sold", sales_receipt=_receipt(50.0, 45.0))

    with signed_in_client(app) as client:
        response = client.get("/")
        assert response.status_code == 200


def test_index_counts_stock_and_unit_totals(app):
    lot = _lot()
    _unit(lot, sold=False, name="Unsold")
    _unit(lot, sold=True, name="Sold", sales_receipt=_receipt(50.0, 45.0))

    captured = {}

    class CapturingIndexView(MyIndexView):
        def render_template(self, template, **kwargs):
            captured.update(_flat(kwargs))
            return "ok"

    with app.test_request_context("/"):
        view = CapturingIndexView()
        view.appbuilder = app.extensions["appbuilder"]
        _index_page(view)

    assert captured["stock_total"] == 1
    assert captured["totals"]["units"] == 2


def test_index_aggregates_totals_across_lots_and_boxes(app):
    lot = _lot(name="Lot A", price=100.0)
    box = _box(name="Box A")
    receipt = _receipt(sold_price=60.0, net_sold=54.0)
    _unit(lot, box=box, sold=True, sales_receipt=receipt, name="Sold Unit")
    _unit(lot, box=box, sold=False, name="Unsold Unit")

    po = PurchaseOrder(date=datetime.date(2024, 1, 1), price=10.0, notes="tape")
    db.session.add(po)
    db.session.commit()

    captured = {}

    class CapturingIndexView(MyIndexView):
        def render_template(self, template, **kwargs):
            captured.update(_flat(kwargs))
            return "ok"

    with app.test_request_context("/"):
        view = CapturingIndexView()
        view.appbuilder = app.extensions["appbuilder"]
        _index_page(view)

    assert captured["stock_total"] == 1
    assert captured["totals"]["units"] == 2
    assert captured["supply_total"] == 10.0
    assert captured["totals"]["gross"] == 60.0
    assert captured["totals"]["net"] == 54.0
    assert captured["totals"]["fees"] == 6.0
    assert captured["totals"]["profit"] == -46.0
    assert captured["total_net_profit"] == -56.0
    assert captured["profit_margin"] == pytest.approx(-56.0 / 54.0 * 100)
    assert captured["supply_per_unit"] == 5.0
    # (100.0 capital / 2 units) / (1 - 10% fees) + 5.0 supplies per unit
    assert captured["breakeven_per_unit"] == pytest.approx(50.0 / 0.9 + 5.0)

    box_totals = captured["box_totals"]
    assert box_totals[box.id]["units"] == 2
    assert box_totals[box.id]["sold_units"] == 1
    assert box_totals[box.id]["instock"] == 1
    assert box_totals[box.id]["gross"] == 60.0
    assert box_totals[box.id]["net"] == 54.0
    # capital comes from the lot's per-unit price (100.0 / 2 units = 50.0),
    # added once for each of the box's units.
    assert box_totals[box.id]["capital"] == 100.0

    lot_totals = captured["lot_totals"]
    assert lot_totals[lot.id]["gross"] == 60.0
    assert lot_totals[lot.id]["net"] == 54.0
    assert lot_totals[lot.id]["instock"] == 1
    assert captured["totals"]["units"] == 2
    assert captured["totals"]["sold_units"] == 1
    assert captured["totals"]["instock"] == 1


def test_index_handles_units_without_storage_box(app):
    lot = _lot(name="Lot B", price=50.0)
    receipt = _receipt(sold_price=30.0, net_sold=27.0)
    _unit(lot, box=None, sold=True, sales_receipt=receipt, name="Sold, No Box")

    captured = {}

    class CapturingIndexView(MyIndexView):
        def render_template(self, template, **kwargs):
            captured.update(_flat(kwargs))
            return "ok"

    with app.test_request_context("/"):
        view = CapturingIndexView()
        view.appbuilder = app.extensions["appbuilder"]
        _index_page(view)

    assert captured["box_totals"][0]["name"] == "No Box Assigned"
    assert captured["box_totals"][0]["gross"] == 30.0
    assert captured["box_totals"][0]["net"] == 27.0


def test_index_handles_units_without_purchase_lot(app):
    lot = _lot(name="Lot C", price=40.0)
    box = _box(name="Box C")
    _unit(lot, box=box, sold=False, name="Unsold, With Lot")
    _unit(None, box=box, sold=False, name="Unsold, No Lot")
    receipt = _receipt(sold_price=20.0, net_sold=18.0)
    _unit(None, box=box, sold=True, sales_receipt=receipt, name="Sold, No Lot")

    captured = {}

    class CapturingIndexView(MyIndexView):
        def render_template(self, template, **kwargs):
            captured.update(_flat(kwargs))
            return "ok"

    with app.test_request_context("/"):
        view = CapturingIndexView()
        view.appbuilder = app.extensions["appbuilder"]
        _index_page(view)

    # Only the unit in Lot C adds capital; the lot-less units add none.
    assert captured["box_totals"][box.id]["capital"] == 40.0
    assert captured["box_totals"][box.id]["gross"] == 20.0
    assert captured["box_totals"][box.id]["net"] == 18.0
    assert captured["totals"]["gross"] == 20.0
    assert captured["totals"]["net"] == 18.0
    assert captured["lot_totals"][lot.id]["gross"] == 0
    assert captured["totals"]["units"] == 3

    with signed_in_client(app) as client:
        assert client.get("/").status_code == 200


def test_index_splits_a_multi_unit_receipt_across_its_units(app):
    lot_a = _lot(name="Lot A", price=30.0)
    lot_b = _lot(name="Lot B", price=30.0)
    box = _box(name="Box A")
    receipt = _receipt(sold_price=90.0, net_sold=81.0)
    _unit(lot_a, box=box, sold=True, sales_receipt=receipt, name="One")
    _unit(lot_a, box=None, sold=True, sales_receipt=receipt, name="Two")
    _unit(lot_b, box=box, sold=True, sales_receipt=receipt, name="Three")

    captured = {}

    class CapturingIndexView(MyIndexView):
        def render_template(self, template, **kwargs):
            captured.update(_flat(kwargs))
            return "ok"

    with app.test_request_context("/"):
        view = CapturingIndexView()
        view.appbuilder = app.extensions["appbuilder"]
        _index_page(view)

    assert captured["lot_totals"][lot_a.id]["gross"] == 60.0
    assert captured["lot_totals"][lot_b.id]["gross"] == 30.0
    assert captured["box_totals"][box.id]["net"] == 54.0
    assert captured["box_totals"][0]["net"] == 27.0
    assert captured["totals"]["gross"] == 90.0


def test_index_query_count_does_not_grow_with_inventory(app):
    from sqlalchemy import event

    def queries_for_index():
        statements = []

        def count(*args, **kwargs):
            statements.append(args[2])

        db.session.expunge_all()
        event.listen(db.engine, "before_cursor_execute", count)
        try:
            with app.test_request_context("/"):
                view = MyIndexView()
                view.appbuilder = app.extensions["appbuilder"]
                view.render_template = lambda template, **kwargs: "ok"
                _index_page(view)
        finally:
            event.remove(db.engine, "before_cursor_execute", count)
        return len(statements)

    lot = _lot()
    box = _box()
    _unit(lot, box=box, sold=True, sales_receipt=_receipt(10.0, 9.0))
    small = queries_for_index()

    for i in range(10):
        lot = _lot(name=f"Lot {i}")
        box = _box(name=f"Box {i}")
        receipt = _receipt(10.0, 9.0)
        _unit(lot, box=box, sold=True, sales_receipt=receipt, name=f"Sold {i}")
        _unit(lot, box=box, sold=True, sales_receipt=receipt, name=f"Also {i}")
        _unit(lot, box=None, sold=False, name=f"Unsold {i}")

    assert queries_for_index() == small


def test_index_renders_with_empty_inventory(app):
    with signed_in_client(app) as client:
        response = client.get("/")
        assert response.status_code == 200


def test_index_renders_with_no_sales(app):
    lot = _lot()
    _unit(lot, sold=False, name="Unsold")

    with signed_in_client(app) as client:
        response = client.get("/")
        assert response.status_code == 200


@pytest.mark.parametrize(
    "path", ["/syncebaylistings", "/syncebayorders", "/syncebayordersdeep"]
)
def test_ebay_sync_without_connect_ebay_says_what_to_do(
    app, monkeypatch, inline_sync, path
):
    monkeypatch.setitem(app.config["EBAY_SETTINGS"], "OAUTH_REFRESH_TOKEN", "")
    monkeypatch.setattr(oauth, "_oauth", {})
    client = signed_in_client(app)

    response = client.get(path, headers={"Accept": "application/json"})

    assert response.status_code == 200
    job = client.get(response.get_json()["url"]).get_json()
    assert "Connect eBay" in job["log"]
    assert job["errors"] == 1


def test_index_asks_to_reorder_supplies_running_low(app):
    db.session.add_all(
        [
            Supply(name="LP Mailers", quantity=3, min_quantity=5),
            Supply(name="Packing Tape Rolls", quantity=0, min_quantity=0),
            Supply(name="Shipping Label Roll", quantity=4, min_quantity=1),
        ]
    )
    db.session.commit()

    with signed_in_client(app) as client:
        html = home_html(client)

    assert "Time to reorder" in html
    assert "LP Mailers</a> (3 left)" in html
    assert "Packing Tape Rolls" not in html
    assert "Shipping Label Roll" not in html


def test_index_has_no_reorder_banner_when_supplies_are_stocked(app):
    db.session.add(Supply(name="LP Mailers", quantity=30, min_quantity=5))
    db.session.commit()

    with signed_in_client(app) as client:
        html = home_html(client)

    assert "Time to reorder" not in html


def test_index_takes_expenses_off_the_net_profit_by_category(app):
    lot = _lot(price=100.0)
    _unit(lot, sold=True, name="Sold", sales_receipt=_receipt(200.0, 180.0))
    for category, amount in [("other", 5.0), ("advertising", 10.0), ("other", 1.5)]:
        db.session.add(
            Expense(date=datetime.date(2024, 3, 1), category=category, amount=amount)
        )
    db.session.commit()

    captured = {}

    class CapturingIndexView(MyIndexView):
        def render_template(self, template, **kwargs):
            captured.update(_flat(kwargs))
            return "ok"

    with app.test_request_context("/"):
        view = CapturingIndexView()
        view.appbuilder = app.extensions["appbuilder"]
        _index_page(view)

    assert captured["expenses"] == [
        ("Advertising (line 8)", 10.0),
        ("Other (line 27a)", 6.5),
    ]
    assert captured["expense_total"] == 16.5
    # 180.0 net sold - 100.0 lot - 16.5 expenses
    assert captured["total_net_profit"] == 63.5

    with signed_in_client(app) as client:
        html = home_html(client)
    assert "Other expenses: <strong>$16.50</strong>" in html
    assert "Advertising (line 8)" in html


def test_index_counts_expenses_on_a_purchase_order_as_expenses_not_supplies(app):
    order = PurchaseOrder(date=datetime.date(2024, 1, 1), price=100.0, notes="Uline")
    db.session.add(order)
    db.session.add(
        Expense(
            date=datetime.date(2024, 1, 1),
            category="supplies",
            amount=40.0,
            purchase_order=order,
        )
    )
    db.session.commit()

    captured = {}

    class CapturingIndexView(MyIndexView):
        def render_template(self, template, **kwargs):
            captured.update(_flat(kwargs))
            return "ok"

    with app.test_request_context("/"):
        view = CapturingIndexView()
        view.appbuilder = app.extensions["appbuilder"]
        _index_page(view)

    assert captured["supply_total"] == 60.0
    assert captured["expense_total"] == 40.0
    # The order's 100.0, counted once.
    assert captured["total_net_profit"] == -100.0


def test_index_shows_units_sold_and_stock_beside_each_lot_and_box(app):
    lot = _lot(name="Crate Find")
    box = _box(name="Back Shelf")
    _unit(lot, box=box, sold=False, name="Unsold")
    _unit(lot, box=box, sold=True, sales_receipt=_receipt(50.0, 45.0), name="Sold")

    with signed_in_client(app) as client:
        page = home_html(client)

    assert "<th>Units Sold</th>" in page
    for name in ("Crate Find", "Back Shelf"):
        row = page.split("<td>" + name + "</td>")[1].split("</tr>")[0]
        # Units, Units Sold, Stock
        assert ">2<" in row and ">1<" in row


def test_index_groups_its_alerts_above_the_listings(app):
    lot = _lot()
    supply = Supply(name="Mailers", quantity=0, min_quantity=5)
    db.session.add(supply)
    db.session.commit()
    _unit(lot)

    with signed_in_client(app) as client:
        page = home_html(client)

    assert page.index("Time to reorder") < page.index("<h2>Listings</h2>")
    assert page.index("<h2>Listings</h2>") < page.index("<h2>Stock</h2>")
    assert page.index("<h2>Stock</h2>") < page.index("Year to date")
    assert page.index("Year to date") < page.index("All time: Sales by marketplace")
    assert page.index("All time: Sales by marketplace") < page.index("<h2>Money</h2>")
    assert "<h2>All time</h2>" not in page
    # The shop's name is a small footer, not a heading.
    assert "<h1>" not in page
    assert page.rindex("Fire &amp; Bones Collectibles") > page.index("<h2>Money</h2>")
    # One footer, without Flask-AppBuilder's rule.
    assert page.count("<footer") == 1 and "<hr" not in page
