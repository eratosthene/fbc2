from fbc.models.inventory import Unit
from fbc.views.inventory import UnitModelView


def test_grades_column_joins_the_three_grades():
    unit = Unit(record_grade="NM", sleeve_grade="VG+", dust_jacket_grade="VG")
    assert unit.grades_column() == "NM/VG+/VG"


def test_grades_column_shows_none_for_a_missing_grade():
    unit = Unit(record_grade="VG+", sleeve_grade="VG")
    assert unit.grades_column() == "VG+/VG/None"


def test_units_list_has_one_grades_column():
    columns = UnitModelView.list_columns
    assert "grades_column" in columns
    assert not {"record_grade", "sleeve_grade", "dust_jacket_grade"} & set(columns)
