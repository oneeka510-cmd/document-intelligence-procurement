"""Run the bundled project sample through the configured AI provider."""

import base64
from pathlib import Path

from app.service import analyze_project


ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "sample_documents"
OUTPUT = ROOT / "output" / "pdf" / "ai_techno_commercial_evaluation.pdf"


def _read(name: str) -> bytes:
    return (SAMPLES / name).read_bytes()


def main() -> None:
    result = analyze_project(
        _read("Asterion_Technical_Requirements.pdf"),
        "Asterion_Technical_Requirements.pdf",
        _read("Asterion_BOQ.xlsx"),
        "Asterion_BOQ.xlsx",
        _read("Meridian_Quotation.pdf"),
        "Meridian_Quotation.pdf",
        _read("NovaProcess_Quotation.pdf"),
        "NovaProcess_Quotation.pdf",
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(base64.b64decode(result.report_pdf_base64))
    print(f"provider narrative: {result.ai_narrative.executive_summary}")
    print(f"warnings: {len(result.extraction_warnings)}")
    for warning in result.extraction_warnings:
        print(warning)
    print(f"written: {OUTPUT}")


if __name__ == "__main__":
    main()
