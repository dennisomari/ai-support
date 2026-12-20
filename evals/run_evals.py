from app.ai.decide import decide
from evals.golden_emails import GOLDEN_EMAILS


def main() -> None:
    failures = 0
    for case in GOLDEN_EMAILS:
        result = decide(case["email"])
        section_matches = result.section == case["section"]
        action_matches = result.action == case["action"]
        passed = section_matches and action_matches
        failures += not passed
        print(
            f"{'PASS' if passed else 'FAIL'} {case['name']}: "
            f"section={result.section} ({'ok' if section_matches else 'expected ' + case['section']}), "
            f"action={result.action} ({'ok' if action_matches else 'expected ' + case['action']})"
        )
    if failures:
        raise SystemExit(f"{failures} evaluation case(s) failed.")
    print(f"All {len(GOLDEN_EMAILS)} evaluation cases passed.")


if __name__ == "__main__":
    main()
