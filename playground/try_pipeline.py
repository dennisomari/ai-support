"""Try the pipeline on one question without Gmail.
uv run python -m playground.try_pipeline "I weigh 90 kg. Which paddle board should I choose?"
"""

import sys
from app.ai.decide import decide

def main() -> None:
    question = " ".join(sys.argv[1:] or ["I weigh 90 kg. Which paddle board should i choose?"])
    thread = f"Subject: Question\n\nCustomer (Test <test@example.com>):\n{question}"
    print(decide(thread).model_dump_json(indent=2))

if __name__ == "__main__":
    main()