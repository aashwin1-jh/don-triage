# CLAUDE.md

## Project
DON Triage: extracts structured, verified facts from WHO Disease Outbreak News reports for a human analyst.

## Rules
- Public data only. Never add patient data, company data or any secret.
- Never put an API key in code. Load it from the environment (.env).
- Every value the model extracts must be backed by an exact quote from the source text.
- If a fact is not in the source, the answer is "not_stated". Never guess.
- Keep model names in one file (src/config.py), not scattered in code.
- Keep functions short, add a one-line comment saying what each does, and explain non-obvious code.
- Before editing files, propose a short plan and wait for my approval.
- After each change, run the tests and show me the result.
- The Streamlit app (app.py) is browse mode only: it must never import `anthropic` or call the API.
- Never write the gold labels (data/gold/gold_labels.json); the author labels them by hand.

## API notes (Claude 5.5 models)
- Do not send `temperature`, `top_p` or `top_k`: non-default values are rejected. Stability comes from the schema, the prompt rules and the verifier.
- Do not send `thinking` or `budget_tokens`; thinking is adaptive by default.
- Structured output uses `messages.parse(output_format=<pydantic model>)`; all calls go through `src/llm.py`.

## Commands
- Run tests: pytest
- Fetch reports: python -m src.fetch --limit 5
- Run pipeline: python -m src.pipeline --limit 3
- Evaluate: python -m eval.run_eval
- Dashboard: streamlit run app.py
