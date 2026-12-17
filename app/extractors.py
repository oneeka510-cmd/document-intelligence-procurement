"""Deterministic local PDF and spreadsheet extraction."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd
import pymupdf

from app.models import BOQItem, Evidence


@dataclass(frozen=True)
class ExtractedPage:
    page_number: int
    text: str


@dataclass(frozen=True)
class ExtractedDocument:
    filename: str
    pages: list[ExtractedPage]

    def for_llm(self, max_chars: int = 60_000) -> str:
        chunks = [
            f"[SOURCE: {self.filename} | PAGE: {page.page_number}]\n{page.text.strip()}"
            for page in self.pages
            if page.text.strip()
        ]
        return "\n\n".join(chunks)[:max_chars]


def extract_pdf(data: bytes, filename: str) -> ExtractedDocument:
    """Extract text page-by-page, preserving one-based page references."""
    if not data:
        raise ValueError(f"{filename} is empty")
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception as error:
        raise ValueError(f"Could not read PDF {filename}: {error}") from error
    try:
        pages = [
            ExtractedPage(page_number=index + 1, text=page.get_text("text"))
            for index, page in enumerate(document)
        ]
    finally:
        document.close()
    if not any(page.text.strip() for page in pages):
        raise ValueError(
            f"{filename} has no extractable text. OCR/VLM fallback is not enabled for this demo."
        )
    return ExtractedDocument(filename=filename, pages=pages)


def _normalise_header(value: Any) -> str:
    return " ".join(str(value).strip().lower().replace("_", " ").split())


def _find_column(columns: list[Any], aliases: set[str]) -> Any | None:
    for column in columns:
        normalised = _normalise_header(column)
        if normalised in aliases or any(alias in normalised for alias in aliases):
            return column
    return None


def _optional_text(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text or None


def _optional_decimal(value: Any) -> Decimal | None:
    text = _optional_text(value)
    if text is None:
        return None
    cleaned = text.replace(",", "").replace("₹", "").replace("$", "")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def extract_boq(data: bytes, filename: str) -> list[BOQItem]:
    """Parse a CSV/XLSX BOQ using tolerant but deterministic header matching."""
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == ".csv":
            sheets = {"CSV": pd.read_csv(BytesIO(data))}
        elif suffix == ".xlsx":
            sheets = pd.read_excel(BytesIO(data), sheet_name=None)
        else:
            raise ValueError("BOQ must be an .xlsx or .csv file")
    except ValueError:
        raise
    except Exception as error:
        raise ValueError(f"Could not read BOQ {filename}: {error}") from error

    items: list[BOQItem] = []
    for sheet_name, frame in sheets.items():
        if frame.empty:
            continue
        columns = list(frame.columns)
        number_col = _find_column(columns, {"item", "item no", "item number", "sl no"})
        description_col = _find_column(
            columns, {"description", "equipment description", "item description", "equipment"}
        )
        quantity_col = _find_column(columns, {"qty", "quantity", "required quantity"})
        unit_col = _find_column(columns, {"unit", "uom"})
        specification_col = _find_column(
            columns, {"specification", "required specification", "technical specification"}
        )
        if description_col is None:
            continue
        for row_index, row in frame.iterrows():
            description = _optional_text(row.get(description_col))
            if not description:
                continue
            items.append(
                BOQItem(
                    item_number=_optional_text(row.get(number_col)) if number_col else None,
                    description=description,
                    quantity=_optional_decimal(row.get(quantity_col)) if quantity_col else None,
                    unit=_optional_text(row.get(unit_col)) if unit_col else None,
                    required_specification=(
                        _optional_text(row.get(specification_col)) if specification_col else None
                    ),
                    evidence=Evidence(
                        source_filename=filename,
                        page=None,
                        sheet=sheet_name,
                        excerpt=f"Spreadsheet row {row_index + 2}",
                    ),
                )
            )
    if not items:
        raise ValueError(f"No BOQ rows with a description were found in {filename}")
    return items
