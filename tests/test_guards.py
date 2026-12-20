from app.guards import skip_reason


def test_skips_messages_sent_by_support_account() -> None:
    assert (
        skip_reason(
            {"labelIds": ["SENT"]}, {"from": "Support <help@example.com>"}, "help@example.com"
        )
        == "sent by us"
    )


def test_skips_automated_and_bulk_email() -> None:
    message = {"labelIds": []}
    assert skip_reason(message, {"auto-submitted": "auto-replied"}, "help@example.com")
    assert skip_reason(message, {"precedence": "bulk"}, "help@example.com") == "bulk or list mail"


def test_accepts_normal_customer_email() -> None:
    assert (
        skip_reason({"labelIds": []}, {"from": "Customer <c@example.com>"}, "help@example.com")
        is None
    )
