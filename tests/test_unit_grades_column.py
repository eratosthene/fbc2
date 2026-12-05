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


def test_grades_sort_orders_by_the_shown_text():
    from fbc import db

    texts = [
        ("VG", "VG", None),
        ("NM", "VG+", "VG"),
        ("NM", "VG+", None),
    ]
    for i, (r, s, d) in enumerate(texts):
        db.session.add(
            Unit(name=f"u{i}", record_grade=r, sleeve_grade=s, dust_jacket_grade=d)
        )
    db.session.commit()
    rows = db.session.query(Unit).order_by(Unit.grades_sort).all()
    assert [u.grades_column() for u in rows] == sorted(u.grades_column() for u in rows)
