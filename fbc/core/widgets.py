from flask_appbuilder.fieldwidgets import BS3TextFieldWidget
from flask_appbuilder.widgets import ListWidget
from fbc.core import localtime
from wtforms.fields import DateTimeLocalField as WTFDateTimeLocalField
from wtforms.widgets import DateTimeLocalInput, TextArea


class InputModeTextWidget(BS3TextFieldWidget):
    """
    Flask-AppBuilder's text input, asking a phone for a number keypad
    (inputmode="decimal" or "numeric"). It stays a text input, so nothing
    about what is accepted changes. The decimal keypad has no minus sign, so
    only fields that are never negative use it (see CustomModelView.input_modes).
    """

    def __init__(self, inputmode):
        self.inputmode = inputmode

    def __call__(self, field, **kwargs):
        kwargs.setdefault("inputmode", self.inputmode)
        return super().__call__(field, **kwargs)


class BS3DateTimeLocalFieldWidget(DateTimeLocalInput):
    """
    Renders a native HTML5 datetime-local input.

    Flask-AppBuilder's own DateTimePickerWidget wires datetime columns up to
    a date-only bootstrap-datepicker (see appbuilder/js/ab.js), so a value
    picked through it never has a time component and fails the field's
    "%Y-%m-%d %H:%M:%S" validation. The browser's native picker captures
    both, so we use that instead.
    """

    def __call__(self, field, **kwargs):
        kwargs["class"] = "form-control"
        return super().__call__(field, **kwargs)


class DateTimeLocalField(WTFDateTimeLocalField):
    """DateTimeLocalField that treats a blank submission as no value."""

    widget = BS3DateTimeLocalFieldWidget()

    def process_formdata(self, valuelist):
        if valuelist and not valuelist[0].strip():
            valuelist = []
        super().process_formdata(valuelist)


class LocalDateTimeField(DateTimeLocalField):
    """
    A DateTimeLocalField for a naive UTC column: it shows and takes the owner's
    local time (see fbc/core/localtime.py), and saves UTC. `data` stays the local
    time, so a form shown again after an error keeps what was typed.
    """

    def process_data(self, value):
        super().process_data(None if value is None else localtime.local_naive(value))

    def populate_obj(self, obj, name):
        value = self.data
        setattr(obj, name, None if value is None else localtime.to_utc(value))


class TallTextAreaWidget(TextArea):
    """
    A textarea with room for many lines. Flask-AppBuilder's own
    BS3TextAreaFieldWidget always renders 3 rows.
    """

    def __init__(self, rows):
        self.rows = rows

    def __call__(self, field, **kwargs):
        kwargs["class"] = "form-control"
        kwargs["rows"] = self.rows
        return super().__call__(field, **kwargs)


class DiscogsReleaseListWidget(ListWidget):
    template = "widgets/d_r_list.html"


class DiscogsListingListWidget(ListWidget):
    template = "widgets/d_l_list.html"


class DiscogsOrderListWidget(ListWidget):
    template = "widgets/d_o_list.html"


class EbayListingListWidget(ListWidget):
    template = "widgets/e_l_list.html"


class EbayOrderListWidget(ListWidget):
    template = "widgets/e_o_list.html"


class EbayDraftListWidget(ListWidget):
    template = "widgets/e_d_list.html"
