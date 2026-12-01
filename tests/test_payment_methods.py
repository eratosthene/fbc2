import datetime

from fbc.models.sales import (
    PAYMENT_FEE,
    PaymentMethod,
    SalesReceipt,
    earnings_totals,
    seed_payment_methods,
)


def _sale(db, method, price=100.0, net=None, override=None):
    receipt = SalesReceipt(
        date=datetime.date(2026, 12, 1),
        sold_price=price,
        net_sold=price if net is None else net,
        payment_method=method,
        payment_fee_override=override,
    )
    db.session.add(receipt)
    receipt.apply_payment_fee()
    db.session.commit()
    return receipt


def _method(db, percent=0.0, fixed=0.0):
    method = PaymentMethod(name="Test", fee_percent=percent, fixed_fee=fixed)
    db.session.add(method)
    db.session.commit()
    return method


def _fee_lines(receipt):
    return [line for line in receipt.lines if line.kind == PAYMENT_FEE]


def test_percent_only(db):
    receipt = _sale(db, _method(db, percent=3.0))
    assert [line.amount for line in _fee_lines(receipt)] == [-3.0]
    assert receipt.net_sold == 97.0
    assert receipt.lines_total() == 97.0


def test_fixed_only(db):
    receipt = _sale(db, _method(db, fixed=0.49))
    assert [line.amount for line in _fee_lines(receipt)] == [-0.49]
    assert receipt.net_sold == 99.51


def test_percent_and_fixed(db):
    receipt = _sale(db, _method(db, percent=2.29, fixed=0.09), price=20.0)
    assert [line.amount for line in _fee_lines(receipt)] == [-0.55]
    assert receipt.net_sold == 19.45
    assert receipt.lines_total() == 19.45


def test_no_fee_adds_no_line(db):
    receipt = _sale(db, _method(db))
    assert receipt.lines == []
    assert receipt.net_sold == 100.0


def test_no_method_adds_no_line(db):
    receipt = _sale(db, None)
    assert receipt.lines == []


def test_override_replaces_the_computed_fee(db):
    receipt = _sale(db, _method(db, percent=3.0), override=1.25)
    assert [line.amount for line in _fee_lines(receipt)] == [-1.25]
    assert receipt.net_sold == 98.75


def test_editing_the_fee_moves_net_sold_by_the_difference(db):
    receipt = _sale(db, _method(db, percent=3.0))
    receipt.payment_fee_override = 5.0
    receipt.apply_payment_fee()
    assert [line.amount for line in _fee_lines(receipt)] == [-5.0]
    assert receipt.net_sold == 95.0
    receipt.payment_fee_override = 0
    receipt.apply_payment_fee()
    assert receipt.lines == []
    assert receipt.net_sold == 100.0


def test_saving_again_changes_nothing(db):
    receipt = _sale(db, _method(db, percent=3.0))
    receipt.apply_payment_fee()
    assert len(_fee_lines(receipt)) == 1
    assert receipt.net_sold == 97.0


def test_reports_count_the_fee(db):
    _sale(db, _method(db, percent=3.0))
    totals = earnings_totals()
    assert totals["payment_fees"] == -3.0
    assert totals["net"] == 97.0
    assert totals["not_broken_down"] == 0.0


def test_seed_adds_the_five_methods_once(db):
    assert seed_payment_methods() == 5
    assert seed_payment_methods() == 0
    names = {m.name: m for m in db.session.query(PaymentMethod)}
    assert set(names) == {"Cash", "PayPal", "Venmo", "Cash App", "Zelle"}
    assert names["Cash"].fee_for(50) == 0
    assert names["Zelle"].fee_for(50) == 0


def test_receipt_form_saves_method_and_fee_line(db):
    from fbc.models.sales import PaymentMethod
    from auth import signed_in_client

    client = signed_in_client()
    seed_payment_methods()
    pp = db.session.query(PaymentMethod).filter_by(name="PayPal").one()
    pp.fee_percent, pp.fixed_fee = 2.0, 0.5
    db.session.commit()
    assert client.get("/paymentmethodmodelview/list/").status_code == 200

    response = client.post(
        "/salesreceiptmodelview/add",
        data={
            "date": "2026-12-01",
            "sold_price": "50",
            "net_sold": "50",
            "payment_method": str(pp.id),
            "payment_reference": "TX1",
        },
    )
    assert response.status_code == 302
    receipt = db.session.query(SalesReceipt).one()
    assert receipt.payment_reference == "TX1"
    assert [line.amount for line in _fee_lines(receipt)] == [-1.5]
    assert receipt.net_sold == 48.5
