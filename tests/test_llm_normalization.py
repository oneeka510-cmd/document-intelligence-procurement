from app.llm import _normalise_purchase_payload


def test_purchase_payload_normalises_groq_evidence_arrays_and_commas():
    evidence = {
        "source_filename": "invoice.pdf",
        "page": 1,
        "sheet": None,
        "excerpt": "1 Pump 1 set 5,000 5,000",
    }
    payload = {
        "subtotal": "5,000",
        "tax_amount": "900",
        "grand_total": "5,900",
        "lines": [
            {
                "quantity": "1",
                "unit_price": "5,000",
                "line_total": "5,000",
                "evidence": [evidence],
            }
        ],
    }

    result = _normalise_purchase_payload(payload)

    assert result["subtotal"] == "5000"
    assert result["lines"][0]["unit_price"] == "5000"
    assert result["lines"][0]["evidence"] == evidence
