"""Central settings: model names, paths and switches. Change models here only."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# --- Models (one place to edit; see Part 4 of the build guide) ---------------
MODEL_FAST = "claude-haiku-5-5"      # router-style jobs, optional cheaper extraction
MODEL_DEFAULT = "claude-sonnet-5-5"  # extractor and triage
MODEL_STRONG = "claude-opus-5-5"     # verifier Level 2 and eval grading
EXTRACT_MODEL = MODEL_DEFAULT        # swap to MODEL_FAST to compare cost vs accuracy

# Server-side refusal fallback: if a safety classifier declines a request on
# these models, the API re-runs it on a fallback model inside the same call.
# Outbreak text (pathogens) can trip the "bio" classifier, so this is on by
# default. Haiku 5.5 has no server-side fallback, so it is excluded.
USE_REFUSAL_FALLBACK = True
FALLBACK_MODELS = {MODEL_DEFAULT, MODEL_STRONG}
FALLBACK_BETA = "server-side-fallback-2026-07-01"

MAX_TOKENS = 16000  # room for adaptive thinking + the JSON answer

# --- Paths (DON_OUTPUT_DIR lets tests and demos point somewhere else) --------
RAW_DIR = Path(os.getenv("DON_RAW_DIR", ROOT / "data" / "raw"))
OUTPUT_DIR = Path(os.getenv("DON_OUTPUT_DIR", ROOT / "data" / "output"))
GOLD_PATH = ROOT / "data" / "gold" / "gold_labels.json"
RECORDS_PATH = OUTPUT_DIR / "records.json"
AUDIT_LOG_PATH = OUTPUT_DIR / "audit_log.jsonl"
UNMAPPED_PATH = OUTPUT_DIR / "unmapped_names.txt"
BRIEFING_PATH = OUTPUT_DIR / "briefing.md"
DIGEST_CSV_PATH = OUTPUT_DIR / "digest.csv"
DIGEST_HTML_PATH = ROOT / "docs" / "digest.html"
EVAL_JSON_PATH = Path(os.getenv("DON_EVAL_JSON", ROOT / "eval" / "results.json"))
EVAL_MD_PATH = ROOT / "eval" / "results.md"
ALIASES_PATH = ROOT / "config" / "disease_aliases.yaml"
PROFILE_PATH = ROOT / "config" / "country_profile.yaml"

DISCLAIMER = (
    "Demo built from public WHO reports. AI-drafted; requires human review. "
    "Not official guidance."
)
