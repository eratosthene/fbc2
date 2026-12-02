import datetime

from auth import signed_in_client

from fbc import db
from fbc.models.events import Event
from fbc.models.expenses import Expense
from fbc.models.inventory import PurchaseLot, Unit
from fbc.models.other import OtherItem
from fbc.models.sales import PaymentMethod, SalesReceipt
from fbc.sales import report_csv, reports

D = datetime.date
EVERYTHING = reports.Period({"period": "all"})


def _event(name="Fair", start=D(2026, 5, 1), end=D(2026, 5, 1), fee=None):
    event = Event(name=name, start_date=start, end_date=end, entry_fee=fee)
    event.sync_fee_expense()
    db.session.add(event)
    db.session.commit()
    return event


def _sell(event, lot, price, tax=None, method=None):
    receipt = SalesReceipt(
        date=event.start_date,
        event=event,
        sold_price=price,
        net_sold=price,
        sales_tax=tax,
        payment_method=method,
    )
    receipt.apply_payment_fee()
    db.session.add(receipt)
    db.session.add(
        Unit(
            name="U",
            unit_type='12" LP',
            pressing="",
            purchase_lot=lot,
            sold=True,
            sales_receipt=receipt,
            sold_price=price,
        )
    )
    db.session.commit()
    return receipt


def _lot(price=20.0, units=2):
    lot = PurchaseLot(name="Lot", date=D(2026, 1, 1), price=price)
    db.session.add(lot)
    for _ in range(units - 1):
        db.session.add(
            Unit(
                name="Stock",
                unit_type='12" LP',
                pressing="",
                purchase_lot=lot,
                sold=False,
            )
        )
    db.session.commit()
    return lot


def test_an_events_figures_match_its_receipts_fees_cost_and_expenses(app):
    lot = _lot(20.0, 2)  # $10 a Unit
    event = _event(fee=15.0)
    db.session.add(
        Expense(date=D(2026, 5, 1), category="other", amount=5.0, event=event)
    )
    paypal = PaymentMethod(name="PayPal", fee_percent=10.0, fixed_fee=0.0)
    db.session.add(paypal)
    _sell(event, lot, 40.0, tax=3.0, method=paypal)
    db.session.commit()

    (row,) = reports.events_report(EVERYTHING)["rows"]

    assert (row["units"], row["gross"], row["payment_fees"], row["net"]) == (
        1,
        40.0,
        4.0,
        36.0,
    )
    assert (row["cogs"], row["entry_fee"], row["other_expenses"]) == (10.0, 15.0, 5.0)
    assert row["cogs_profit"] == 6.0  # 36 - 10 - 20
    assert row["cash_profit"] == 16.0  # 36 - 20
    assert row["sales_tax"] == 3.0
    assert row["gross"] + row["sales_tax"] != row["net"]


def test_an_event_with_no_sales(app):
    _event()

    d = reports.events_report(EVERYTHING)

    (row,) = d["rows"]
    assert (row["units"], row["gross"], row["cogs_profit"]) == (0, 0.0, 0.0)
    assert d["total"]["profit_per_day"] == 0.0


def test_an_event_with_only_an_entry_fee_is_a_loss(app):
    _event(fee=25.0)

    (row,) = reports.events_report(EVERYTHING)["rows"]

    assert row["cogs_profit"] == -25.0 and row["cash_profit"] == -25.0


def test_a_multi_day_event_is_worked_out_per_day(app):
    lot = _lot(20.0, 2)
    event = _event(start=D(2026, 5, 1), end=D(2026, 5, 3))
    _sell(event, lot, 60.0)

    (row,) = reports.events_report(EVERYTHING)["rows"]

    assert row["days"] == 3
    assert row["gross_per_day"] == 20.0
    assert row["profit_per_day"] == 16.67  # (60 - 10) / 3


def test_events_are_ordered_by_profit_per_day_and_one_can_be_chosen(app):
    lot = _lot(20.0, 3)
    poor = _event("Poor", fee=50.0)
    rich = _event("Rich", start=D(2026, 6, 1), end=D(2026, 6, 1))
    _sell(rich, lot, 40.0)

    rows = reports.events_report(EVERYTHING)["rows"]
    one = reports.events_report(reports.Period({"period": "ytd"}), poor.id)

    assert [r["event"].name for r in rows] == ["Rich", "Poor"]
    assert [r["event"].name for r in one["rows"]] == ["Poor"]
    assert one["chosen"] == poor


def test_other_items_are_left_out(app):
    lot = _lot(20.0, 2)
    event = _event()
    other = _sell(event, lot, 99.0)
    db.session.add(OtherItem(name="Poster", sold=True, sales_receipt_id=other.id))
    db.session.commit()

    (row,) = reports.events_report(EVERYTHING)["rows"]

    assert row["receipts"] == 0 and row["gross"] == 0.0


def test_the_page_and_csv_render(app):
    lot = _lot()
    event = _event(fee=5.0)
    _sell(event, lot, 30.0, tax=2.0)
    with signed_in_client(app) as client:
        for query in ("", "?period=all", "?from=junk", f"?event={event.id}"):
            assert client.get("/eventsreport/" + query).status_code == 200, query
        page = client.get("/eventsreport/?period=all").get_data(as_text=True)
        assert "Fair" in page and "Sales tax collected" in page
        csv = client.get("/eventsreport/download?period=all").get_data(as_text=True)
        assert csv.splitlines()[0].startswith("Event,Start,End,Days")
        assert "Fair,2026-05-01,2026-05-01,1,1,1,30.00" in csv
    assert report_csv.events(EVERYTHING)[0] == "events"
