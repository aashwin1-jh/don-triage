"""A6: standardize disease and country names with a lookup table. Code only, no model."""
import re
from functools import lru_cache

import yaml

from src import config


def _key(name: str) -> str:
    """Lowercase, trim, unify dashes and collapse whitespace."""
    name = name.replace("–", "-").replace("—", "-").replace("’", "'")
    return re.sub(r"\s+", " ", name).strip().lower()


@lru_cache(maxsize=1)
def _tables() -> dict:
    """Load the alias file once: {'diseases': {alias_key: canonical}, 'countries': {...}}."""
    raw = yaml.safe_load(config.ALIASES_PATH.read_text())
    tables = {}
    for kind, groups in raw.items():
        lookup = {}
        for canonical, aliases in groups.items():
            for alias in [canonical, *aliases]:
                lookup[_key(alias)] = canonical
        tables[kind] = lookup
    return tables


def _log_unmapped(kind: str, name: str) -> None:
    """Remember a name we could not map, once, so it can be added to the table."""
    line = f"{kind}: {name}"
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    seen = config.UNMAPPED_PATH.read_text().splitlines() if config.UNMAPPED_PATH.exists() else []
    if line not in seen:
        with config.UNMAPPED_PATH.open("a") as fh:
            fh.write(line + "\n")


def _normalize(kind: str, name: str, log: bool) -> str:
    """Map a name to its canonical form; unknown names are returned unchanged."""
    table = _tables()[kind]
    found = table.get(_key(name))
    if not found:  # retry without a trailing "(...)" note, e.g. "... virus (BVD)"
        found = table.get(_key(re.sub(r"\s+\([^()]*\)\s*$", "", name)))
    if found:
        return found
    if log and name.strip():
        _log_unmapped(kind, name)
    return name


def normalize_disease(name: str, log: bool = True) -> str:
    """Canonical disease name, or the input unchanged (and logged) if unknown."""
    return _normalize("diseases", name, log)


def normalize_country(name: str, log: bool = True) -> str:
    """Canonical country name, or the input unchanged (and logged) if unknown."""
    return _normalize("countries", name, log)
