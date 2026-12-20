from app.ai.rules import resolve_issue
from app.ai.schemas import Issue


def test_slow_leak_requires_valve_check_first() -> None:
    issue = Issue(product="paddle-board", problem="slow-leak")
    assert resolve_issue(issue) == "valve-check"


def test_shipment_actions_are_escalated_even_when_details_are_present() -> None:
    issue = Issue(
        product="shelving",
        problem="damaged-panels",
        order_number="123",
        part_numbers=["HP-S3-04"],
    )
    assert resolve_issue(issue) == "ship-panels"


def test_missing_order_details_are_requested_before_fulfillment() -> None:
    issue = Issue(product="paddle-board", problem="missing-accessory")
    assert resolve_issue(issue) == "ask-details"
