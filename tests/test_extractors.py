from io import BytesIO

from openpyxl import Workbook

from app.extractors import extract_boq


def test_extract_boq_keeps_sheet_and_values():
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "BOQ"
    sheet.append(["Item No", "Equipment Description", "Required Quantity", "Unit", "Required Specification"])
    sheet.append([1, "Battery shredder", 1, "set", "1.5 t/h"])
    buffer = BytesIO()
    workbook.save(buffer)

    items = extract_boq(buffer.getvalue(), "test.xlsx")

    assert len(items) == 1
    assert items[0].description == "Battery shredder"
    assert str(items[0].quantity) == "1"
    assert items[0].evidence.sheet == "BOQ"

