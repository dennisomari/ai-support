from app.ai.agent import write_reply
from app.ai.classifier import classify
from app.ai.rules import CUSTOMER_STEPS, resolve_issue
from app.ai.schemas import Decision


FALLBACK_ACKNOWLEDGEMENT = (
        "Thank you for your  message. A colleague will reply within one business day.\n\n"
        "Harbor & Pine support"
        )

def decide(thread: str, has_attachments: bool = False) -> Decision:
    classification = classify(thread)

    def escalate(reason: str, proposed_action: str | None = None) -> Decision:
        return Decision(
            action="escalate",
            section=classification.section,
            reply=classification.acknowledgement.strip() or FALLBACK_ACKNOWLEDGEMENT,
            reason=reason,
            proposed_action=proposed_action,
        )

    if has_attachments:
        return escalate("Email includes an attachment.")
    if classification.needs_human:
        return escalate(classification.reason)
    if classification.section == "other":
        return escalate("The topic is not covered by approved support information.")

    answer = write_reply(thread, classification.section)
    if answer.action == "escalate":
        return escalate(answer.reasoning)
    if not answer.enough_information:
        return escalate("The approved support information does not answer this question.")
    if answer.issue is not None:
        action = resolve_issue(answer.issue)
        if action not in CUSTOMER_STEPS:
            return escalate(f"Colleague action required: {action}.", proposed_action=action)
    if answer.promises_an_action:
        return escalate("The draft promises an action that requires a colleague.")

    return Decision(
        action="reply",
        section=classification.section,
        reply=answer.reply,
        reason=answer.reasoning,
    )