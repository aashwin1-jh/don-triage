"""One place that talks to Claude: structured output, refusal handling, retry, audit log.

Notes on the API (Claude 5.5 models):
- No `temperature`/`top_p`: non-default sampling values return a 400, so we omit them.
  Output is kept stable by the strict schema, the rules in the prompt and the verifier.
- Thinking is always adaptive; we do not send a `thinking` or `budget_tokens` setting.
- Structured output goes through `messages.parse(output_format=<pydantic model>)`.
"""
import json
import os
import sys
from datetime import datetime, timezone

import anthropic
from dotenv import load_dotenv
from pydantic import ValidationError

from src import config


class RefusalError(RuntimeError):
    """The model declined (safety classifier). Carries the category when known."""


class StructuredCallError(RuntimeError):
    """The model could not produce a valid structured answer after one retry."""


def get_client() -> anthropic.Anthropic:
    """Create the client; the key is read from .env / the environment, never printed."""
    load_dotenv()
    if not (os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN")):
        sys.exit("No API key found. Open the .env file in the project folder and paste your key "
                 "after ANTHROPIC_API_KEY= (no quotes), then save. The key is never printed or committed.")
    return anthropic.Anthropic()


def _audit(entry: dict) -> None:
    """Append one line to the audit log (report id, model, tokens, timestamp)."""
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    entry["timestamp"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with config.AUDIT_LOG_PATH.open("a") as fh:
        fh.write(json.dumps(entry) + "\n")


def _parse_call(client, model: str, system: str, user: str, output_model, max_tokens: int):
    """Send one request; use the beta endpoint only when refusal fallback applies."""
    kwargs = dict(model=model, max_tokens=max_tokens, system=system,
                  messages=[{"role": "user", "content": user}], output_format=output_model)
    if config.USE_REFUSAL_FALLBACK and model in config.FALLBACK_MODELS:
        return client.beta.messages.parse(
            betas=[config.FALLBACK_BETA], fallbacks="default", **kwargs)
    return client.messages.parse(**kwargs)


def call_structured(*, step: str, report_id: str, model: str, system: str, user: str,
                    output_model, client=None, max_tokens: int = config.MAX_TOKENS,
                    meta: dict = None):
    """Call Claude and return a validated `output_model`. Retries once if malformed.

    If `meta` is given it is filled with `served_by` (the model that actually answered,
    which differs from `model` when a refusal fallback ran) and `fallback_used`.
    """
    client = client or get_client()
    last_error = None
    for attempt in (1, 2):
        try:
            resp = _parse_call(client, model, system, user, output_model, max_tokens)
        except ValidationError as err:  # model returned JSON that breaks our schema rules
            last_error = err
            _audit({"step": step, "report_id": report_id, "model": model,
                    "attempt": attempt, "error": "validation_error"})
            continue
        usage = getattr(resp, "usage", None)
        served_by = getattr(resp, "model", None) or model
        _audit({
            "step": step, "report_id": report_id, "model": model,
            "served_by": served_by, "fallback_used": served_by != model, "attempt": attempt,
            "input_tokens": getattr(usage, "input_tokens", None),
            "output_tokens": getattr(usage, "output_tokens", None),
            "stop_reason": resp.stop_reason,
            "request_id": getattr(resp, "_request_id", None),
        })
        if resp.stop_reason == "refusal":
            details = getattr(resp, "stop_details", None)
            raise RefusalError(f"{step} refused for {report_id}: "
                               f"{getattr(details, 'category', None)}")
        if resp.stop_reason == "max_tokens":
            raise StructuredCallError(f"{step} hit max_tokens for {report_id}")
        if resp.parsed_output is not None:
            if meta is not None:
                meta["served_by"] = served_by
                meta["fallback_used"] = served_by != model
            return resp.parsed_output
        last_error = "no parsed output"
    raise StructuredCallError(f"{step} gave no valid structured output for {report_id}: {last_error}")
