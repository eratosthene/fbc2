from flask_appbuilder.fieldwidgets import BS3TextFieldWidget
from flask_appbuilder.models.sqla.interface import SQLAInterface
from wtforms import FloatField
from wtforms.validators import NumberRange, ValidationError

from fbc.core.forms import CustomModelView
from fbc.models.events import Event, default_sales_tax_rate


def not_before_start(form, field):
    if field.data and form.start_date.data and field.data < form.start_date.data:
        raise ValidationError("The End Date can't be before the Start Date.")


EVENT_FORM_EXTRA_FIELDS = {
    # A callable default, so a change to config.py needs no restart of the form.
    "sales_tax_rate": FloatField(
        "Sales Tax Rate (%)",
        default=default_sales_tax_rate,
        validators=[NumberRange(min=0, max=100)],
        widget=BS3TextFieldWidget(),
        description="Typed in, like 8.25. Starts as EVENT_SALES_TAX_RATE in"
        " config.py. Sales tax is kept out of sales and profit.",
    ),
}


class EventModelView(CustomModelView):
    datamodel = SQLAInterface(Event)
    base_order = ("start_date", "desc")
    list_columns = [
        "name",
        "fmt_dates",
        "fmt_entry_fee",
        "fmt_sales_tax_rate",
        "active",
    ]
    add_columns = [
        "name",
        "start_date",
        "end_date",
        "entry_fee",
        "sales_tax_rate",
        "active",
    ]
    edit_columns = add_columns
    show_columns = [
        "name",
        "fmt_dates",
        "fmt_entry_fee",
        "fmt_sales_tax_rate",
        "active",
    ]
    search_columns = ["name", "start_date", "end_date", "entry_fee", "active"]
    label_columns = {
        "fmt_dates": "Dates",
        "fmt_entry_fee": "Entry Fee",
        "fmt_sales_tax_rate": "Sales Tax Rate",
        "sales_tax_rate": "Sales Tax Rate (%)",
    }
    description_columns = {
        "end_date": "The same day as the Start Date for a one-day Event.",
        "entry_fee": "Kept as an Expense in Fees, dated on the Start Date.",
        "active": "The Event the Point of Sale and tag scans use. Marking this"
        " one clears the others.",
    }
    validators_columns = {
        "end_date": [not_before_start],
        "entry_fee": [NumberRange(min=0)],
    }
    add_form_extra_fields = EVENT_FORM_EXTRA_FIELDS
    edit_form_extra_fields = EVENT_FORM_EXTRA_FIELDS

    def _sync(self, item):
        item.make_active()
        item.sync_fee_expense()

    def pre_add(self, item):
        self._sync(item)

    def pre_update(self, item):
        self._sync(item)

    def pre_delete(self, item):
        # The entry fee goes with the Event. Other linked Expenses stay.
        from fbc import db

        expense = item.fee_expense()
        if expense is not None:
            item.expenses.remove(expense)
            db.session.delete(expense)
