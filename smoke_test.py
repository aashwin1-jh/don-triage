"""Smoke test: proves your computer can talk to Claude, through the SAME code path the pipeline uses.

Run once after creating .env:  python smoke_test.py
Costs a fraction of a cent. If it fails, read the message: it says what to fix.
"""
import sys

import anthropic
from pydantic import BaseModel

from src import config
from src.llm import RefusalError, StructuredCallError, call_structured, get_client


class Answer(BaseModel):
    fact: str
    number_of_words: int


def main() -> None:
    client = get_client()  # reads ANTHROPIC_API_KEY from .env; never printed
    try:
        # 1) the guide's 10-line test, on the cheap model
        reply = client.messages.create(
            model=config.MODEL_FAST, max_tokens=300,
            messages=[{"role": "user", "content": "In one sentence, what is an outbreak situation report?"}])
        print("Plain call OK:", next(b.text for b in reply.content if b.type == "text"))
        # 2) structured output + refusal-fallback path, on the default model
        out = call_structured(
            step="smoke_test", report_id="smoke", model=config.MODEL_DEFAULT,
            system="Answer using only the text given.", user="Text: Cholera is an acute diarrhoeal infection.",
            output_model=Answer, client=client)
        print("Structured call OK:", out)
    except anthropic.AuthenticationError:
        sys.exit("Authentication failed: ANTHROPIC_API_KEY is missing or mistyped. "
                 "Create .env with one line: ANTHROPIC_API_KEY=your-key-here")
    except anthropic.NotFoundError as err:
        sys.exit(f"Model not found ({err.message}). Check names in src/config.py against the models page.")
    except anthropic.BadRequestError as err:
        if "credit balance" in err.message:
            sys.exit("Your key works, but the account has no API credit. Add credits under "
                     "Plans & Billing in the Claude Console (the API is billed separately from "
                     "a Claude chat subscription), set a spending limit, then run this again.")
        sys.exit(f"The API rejected the request: {err.message}\n"
                 "If it mentions fallbacks or a beta, set USE_REFUSAL_FALLBACK = False in src/config.py.")
    except (RefusalError, StructuredCallError) as err:
        sys.exit(f"Structured call failed: {err}")
    print("All good. Next: python -m src.pipeline --limit 3")


if __name__ == "__main__":
    main()
