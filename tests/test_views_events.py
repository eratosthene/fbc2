from fbc import db
from fbc.models.events import Event
from fbc.models.expenses import Expense
from fbc.views.events import EventModelView


def test_new_events_start_with_the_default_tax_rate(app, monkeypatch):
    monkeypatch.setitem(app.config, "EVENT_SALES_TAX_RATE", 8.25)
    from fbc.models.events import default_sales_tax_rate

    assert default_sales_tax_rate() == 8.25


def test_view_hooks_keep_fee_and_active_in_step(app):
    view = EventModelView()
    import datetime

    old = Event(
        name="Old",
        start_date=datetime.date(2026, 1, 1),
        end_date=datetime.date(2026, 1, 1),
        active=True,
    )
    db.session.add(old)
    db.session.commit()
    new = Event(
        name="New",
        start_date=datetime.date(2026, 2, 1),
        end_date=datetime.date(2026, 2, 3),
        entry_fee=25,
        active=True,
    )
    view.pre_add(new)
    db.session.add(new)
    db.session.commit()

    assert old.active is False
    assert db.session.query(Expense).one().amount == 25

    view.pre_delete(new)
    db.session.delete(new)
    db.session.commit()
    assert db.session.query(Expense).count() == 0
