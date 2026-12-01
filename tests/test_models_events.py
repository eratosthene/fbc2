import datetime

from fbc import db
from fbc.models.events import Event, active_event
from fbc.models.expenses import Expense

D = datetime.date


def _event(**kw):
    kw.setdefault("name", "Record Fair")
    kw.setdefault("start_date", D(2026, 5, 1))
    kw.setdefault("end_date", D(2026, 5, 2))
    event = Event(**kw)
    event.make_active()
    event.sync_fee_expense()
    db.session.add(event)
    db.session.commit()
    return event


def _fees():
    return db.session.query(Expense).filter_by(event_fee=True).all()


def test_entry_fee_makes_a_linked_expense_in_fees_on_the_start_date(app):
    event = _event(entry_fee=40)

    (fee,) = _fees()
    assert (fee.event, fee.category, fee.amount, fee.date) == (
        event,
        "fees",
        40,
        D(2026, 5, 1),
    )


def test_fee_expense_follows_a_changed_fee_and_start_date(app):
    event = _event(entry_fee=40)
    event.entry_fee = 55
    event.start_date = D(2026, 4, 30)
    event.sync_fee_expense()
    db.session.commit()

    (fee,) = _fees()
    assert (fee.amount, fee.date) == (55, D(2026, 4, 30))


def test_no_fee_means_no_expense_and_clearing_the_fee_removes_it(app):
    event = _event()
    assert _fees() == []

    event.entry_fee = 10
    event.sync_fee_expense()
    db.session.commit()
    assert len(_fees()) == 1

    event.entry_fee = None
    event.sync_fee_expense()
    db.session.commit()
    assert _fees() == []


def test_other_expenses_can_link_and_survive_the_event_losing_its_fee(app):
    event = _event(entry_fee=10)
    table = Expense(date=D(2026, 5, 1), category="rent", amount=20, event=event)
    db.session.add(table)
    db.session.commit()

    event.entry_fee = 0
    event.sync_fee_expense()
    db.session.commit()

    assert db.session.query(Expense).all() == [table]
    assert table.event is event


def test_deleting_an_event_unlinks_its_other_expenses(app):
    event = _event()
    table = Expense(date=D(2026, 5, 1), category="rent", amount=20, event=event)
    db.session.add(table)
    db.session.commit()

    db.session.delete(event)
    db.session.commit()

    assert table.event_id is None


def test_only_one_event_is_active(app):
    first = _event(name="A", active=True)
    second = _event(name="B", active=True)

    assert first.active is False
    assert active_event() is second
