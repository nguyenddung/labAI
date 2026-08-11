from app.pii import scrub_text, scrub_value


def test_scrub_email() -> None:
    out = scrub_text("Email me at student@vinuni.edu.vn")
    assert "student@" not in out
    assert "REDACTED_EMAIL" in out


def test_scrub_common_vietnamese_phone_formats() -> None:
    phone_numbers = (
        "0901234567",
        "090 123 4567",
        "090.123.4567",
        "090-123-4567",
        "+84 90 123 4567",
    )

    for phone_number in phone_numbers:
        out = scrub_text(f"Contact: {phone_number}")
        assert phone_number not in out
        assert "REDACTED_PHONE_VN" in out


def test_scrub_identity_payment_and_address_patterns() -> None:
    raw_values = {
        "cccd": "001234567890",
        "credit_card": "4111 1111 1111 1111",
        "passport": "Passport: B1234567",
        "address": "Dia chi: 12 Nguyen Trai, Quan 1",
    }

    for pii_type, raw_value in raw_values.items():
        out = scrub_text(f"Sensitive value: {raw_value}")
        assert raw_value not in out
        assert f"REDACTED_{pii_type.upper()}" in out


def test_scrub_value_redacts_nested_strings_and_keys() -> None:
    raw = {
        "student@vinuni.edu.vn": {
            "contacts": ["090 123 4567", {"card": "4111-1111-1111-1111"}]
        }
    }

    safe = scrub_value(raw)
    rendered = repr(safe)

    assert "student@vinuni.edu.vn" not in rendered
    assert "090 123 4567" not in rendered
    assert "4111-1111-1111-1111" not in rendered
    assert "REDACTED_EMAIL" in rendered
    assert "REDACTED_PHONE_VN" in rendered
    assert "REDACTED_CREDIT_CARD" in rendered
