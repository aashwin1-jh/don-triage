"""Make shields.io badges from the latest evaluation and put them under the README title.

Run after `python -m eval.run_eval`:   python -m scripts.make_badge

Reads eval/results.json (falls back to eval/results.md), writes docs/badges.md, and replaces
the block between <!-- badges:start --> and <!-- badges:end --> in README.md (GitHub cannot
include one file inside another, so the script copies the badge line in).
Colours: green when field accuracy >= 90% / made-up rate <= 2%, yellow otherwise. Never red.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
RESULTS_JSON, RESULTS_MD = ROOT / "eval" / "results.json", ROOT / "eval" / "results.md"
BADGES_MD, README = ROOT / "docs" / "badges.md", ROOT / "README.md"
START, END = "<!-- badges:start -->", "<!-- badges:end -->"


def read_results(json_path: Path = RESULTS_JSON, md_path: Path = RESULTS_MD):
    """Return (field_accuracy, made_up_rate, gold_size); None for a value that is missing."""
    if json_path.exists():
        r = json.loads(json_path.read_text())
        return r.get("overall_field_accuracy"), r.get("made_up_number_rate"), r.get("gold_size")
    if md_path.exists():  # same numbers, read back out of the markdown table
        md = md_path.read_text()
        pct = lambda label: (m := re.search(rf"\|\s*{label}[^|]*\|\s*([\d.]+)%", md)) and float(m.group(1))  # noqa: E731
        size = re.search(r"Gold set:\s*\*\*(\d+)\*\*", md)
        return pct("Overall field accuracy"), pct("Made-up-number rate"), int(size.group(1)) if size else None
    sys.exit("No evaluation results found. Run: python -m eval.run_eval")


def badge(label: str, message: str, color: str, alt: str) -> str:
    """One shields.io static badge as Markdown. '-' and '_' are doubled, the rest percent-encoded."""
    esc = lambda s: quote(s.replace("-", "--").replace("_", "__"), safe="")  # noqa: E731
    return f"![{alt}](https://img.shields.io/badge/{esc(label)}-{esc(message)}-{color})"


def make_badges(accuracy, made_up, gold_size) -> list:
    """The three badges. Green only when the thresholds are met; yellow otherwise (including n/a)."""
    shown = lambda v: "n/a" if v is None else f"{v:g}%"  # noqa: E731
    return [
        badge("field accuracy", shown(accuracy), "brightgreen" if accuracy is not None and accuracy >= 90 else "yellow", "Field accuracy"),
        badge("made-up numbers", shown(made_up), "brightgreen" if made_up is not None and made_up <= 2 else "yellow", "Made-up numbers"),
        badge("gold set", f"{gold_size} reports" if gold_size else "n/a", "blue", "Gold set"),
    ]


def update_readme(text: str, badges_line: str) -> str:
    """Put the badges between the markers, creating the block right under the title if absent."""
    block = f"{START}\n{badges_line}\n{END}"
    if START in text and END in text:
        return re.sub(rf"{re.escape(START)}.*?{re.escape(END)}", lambda _: block, text, flags=re.S)
    head, _, rest = text.partition("\n")  # first line is the title
    return f"{head}\n\n{block}\n{rest}"


def main() -> None:
    badges = make_badges(*read_results())
    BADGES_MD.parent.mkdir(parents=True, exist_ok=True)
    BADGES_MD.write_text("\n".join(badges) + "\n")
    README.write_text(update_readme(README.read_text(), " ".join(badges)))
    print("\n".join(badges))
    print(f"\nwrote {BADGES_MD} and updated {README}")


if __name__ == "__main__":
    main()
