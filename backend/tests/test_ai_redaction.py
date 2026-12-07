from app.ai_assist import redact_context


def test_ai_context_redacts_common_direct_identifiers():
    source = (
        "patient name: Priya Sharma | DOB: 02-01-1988 | "
        "email priya@example.com | mobile +91 9876543210 | "
        "Aadhaar 1234 5678 9012 | PAN ABCDE1234F | policy number: POL-ABC123456"
    )
    result = redact_context(source)
    assert "Priya Sharma" not in result
    assert "02-01-1988" not in result
    assert "priya@example.com" not in result
    assert "9876543210" not in result
    assert "1234 5678 9012" not in result
    assert "ABCDE1234F" not in result
    assert "POL-ABC123456" not in result
    assert "[REDACTED_NAME]" in result


def test_ai_redaction_does_not_claim_to_be_full_anonymisation():
    import inspect
    assert "not a guarantee of anonymisation" in inspect.getdoc(redact_context)
