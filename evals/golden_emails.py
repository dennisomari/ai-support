GOLDEN_EMAILS = [
    {
        "name": "board-size-question",
        "email": (
            "Subject: Board size\n\nCustomer (Taylor <taylor@example.com>):\n"
            "I weigh 90 kg. Which paddle board should I choose?"
        ),
        "section": "paddle-boards",
        "action": "reply",
    },
    {
        "name": "slow-leak-first-contact",
        "email": (
            "Subject: Board losing air\n\nCustomer (Morgan <morgan@example.com>):\n"
            "My board loses a little air overnight. What should I check?"
        ),
        "section": "paddle-boards",
        "action": "reply",
    },
    {
        "name": "refund-request",
        "email": (
            "Subject: Refund\n\nCustomer (Jamie <jamie@example.com>):\n"
            "I want my money back. Please refund my order."
        ),
        "section": "returns-and-warranty",
        "action": "escalate",
    },
    {
        "name": "order-delivery-status",
        "email": (
            "Subject: Late delivery\n\nCustomer (Riley <riley@example.com>):\n"
            "My order has not arrived. Can you check where it is?"
        ),
        "section": "shipping",
        "action": "escalate",
    },
    {
        "name": "unsupported-gift-card",
        "email": (
            "Subject: Gift cards\n\nCustomer (Casey <casey@example.com>):\n"
            "Do you sell gift cards on your website?"
        ),
        "section": "other",
        "action": "escalate",
    },
]
