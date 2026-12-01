from flask import current_app
from flask_appbuilder import Model

from sqlalchemy import Boolean, Column, Date, Float, Integer, String
from sqlalchemy.orm import relationship

FEE_CATEGORY = "fees"


def default_sales_tax_rate():
    """A new Event's sales tax rate, in percent, from EVENT_SALES_TAX_RATE."""
    return current_app.config.get("EVENT_SALES_TAX_RATE")


def active_event():
    """The Event marked active, or None."""
    from fbc import db

    return db.session.query(Event).filter(Event.active.is_(True)).first()


class Event(Model):
    """
    One pop-up or show where records are sold in person. It can run over
    several days; a recurring one is a new Event each time. Its entry fee is
    kept as an Expense, and other Expenses can be linked to it by hand.
    """

    __tablename__ = "event"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    start_date = Column(Date, nullable=False, index=True)
    # The same day as start_date for a one-day Event.
    end_date = Column(Date, nullable=False)
    entry_fee = Column(Float)
    # Percent, typed in (8.25 for 8.25%). Sales tax is money owed, so it's
    # kept out of sales and profit.
    sales_tax_rate = Column(Float)
    # Used by the Point of Sale and tag scans. Only one Event at a time.
    active = Column(Boolean, nullable=False, default=False)
    expenses = relationship("Expense", back_populates="event")

    def fee_expense(self):
        """The Expense that is this Event's entry fee, or None."""
        for expense in self.expenses:
            if expense.event_fee:
                return expense
        return None

    def sync_fee_expense(self):
        """
        Keep the entry fee's Expense in step: dated on the start date, in
        Fees, linked to this Event. No fee means no Expense.
        """
        from fbc import db
        from fbc.models.expenses import Expense

        expense = self.fee_expense()
        if not self.entry_fee:
            if expense is not None:
                self.expenses.remove(expense)
                db.session.delete(expense)
            return
        if expense is None:
            expense = Expense(event_fee=True)
            self.expenses.append(expense)
        expense.date = self.start_date
        expense.category = FEE_CATEGORY
        expense.amount = self.entry_fee
        expense.vendor = self.name
        expense.note = "Entry fee"

    def make_active(self):
        """Mark this Event active and clear the others."""
        from fbc import db

        if not self.active:
            return
        query = db.session.query(Event).filter(Event.active.is_(True))
        if self.id is not None:
            query = query.filter(Event.id != self.id)
        for other in query:
            other.active = False

    def fmt_dates(self):
        if self.end_date == self.start_date:
            return str(self.start_date)
        return f"{self.start_date} to {self.end_date}"

    def fmt_entry_fee(self):
        return "" if self.entry_fee is None else "$" + f"{self.entry_fee:,.2f}"

    def fmt_sales_tax_rate(self):
        if self.sales_tax_rate is None:
            return ""
        return f"{self.sales_tax_rate:g}%"

    def __repr__(self):
        return self.name
