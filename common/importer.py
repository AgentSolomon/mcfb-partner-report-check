"""Column-mapping import layer.

Their Saturday files will not have our column names. This module maps any
CSV/Excel file onto a kit's canonical schema in three passes:

  1. exact match on the field name or a known alias (after normalizing case,
     spaces and punctuation)
  2. fuzzy match (difflib) for near misses like "Agency Nbr" vs "agency_no"
  3. Claude, given the unmatched headers and a few sample rows

The result is saved to mappings/<kit>.<table>.json, so it is reviewed once
(in the UI or by editing the JSON) and reused instantly after that.

CLI:  python -m common.importer <kit> <table> <file>
"""
from __future__ import annotations

import difflib
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from . import claude
from .config import ROOT

MAPPINGS_DIR = ROOT / "mappings"


@dataclass
class Field:
    name: str
    dtype: str = "str"  # str | float | int | date | bool
    required: bool = True
    aliases: list[str] = field(default_factory=list)
    default: object = None
    description: str = ""


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def read_table(src, name: str | None = None) -> pd.DataFrame:
    """Read a CSV or Excel file (path or uploaded file object)."""
    name = name or getattr(src, "name", str(src))
    if str(name).lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(src)
    else:
        df = pd.read_csv(src, dtype=str, keep_default_na=False, na_values=[""])
    df.columns = [str(c).strip() for c in df.columns]
    return df


# ------------------------------------------------------------------ mapping
def _rule_mapping(headers: list[str], schema: list[Field]) -> dict[str, str | None]:
    by_norm = {norm(h): h for h in headers}
    used: set[str] = set()
    mapping: dict[str, str | None] = {}
    for f in schema:
        hit = None
        for cand in [f.name, *f.aliases]:
            h = by_norm.get(norm(cand))
            if h and h not in used:
                hit = h
                break
        mapping[f.name] = hit
        if hit:
            used.add(hit)
    # fuzzy pass for what is left
    for f in schema:
        if mapping[f.name]:
            continue
        free = {norm(h): h for h in headers if h not in used}
        best, score = None, 0.0
        for cand in [f.name, *f.aliases]:
            for nh, h in free.items():
                r = difflib.SequenceMatcher(None, norm(cand), nh).ratio()
                if r > score:
                    best, score = h, r
        if best and score >= 0.82:
            mapping[f.name] = best
            used.add(best)
    return mapping


def _claude_mapping(df: pd.DataFrame, schema: list[Field], mapping: dict) -> dict:
    missing = [f for f in schema if not mapping.get(f.name)]
    free = [h for h in df.columns if h not in mapping.values()]
    if not missing or not free:
        return mapping
    sample = df[free].head(5).to_csv(index=False)
    fields_txt = "\n".join(
        f"- {f.name} ({f.dtype}{', required' if f.required else ''}): {f.description}"
        for f in missing
    )
    schema_json = {
        "type": "object",
        "properties": {
            "matches": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "field": {"type": "string", "enum": [f.name for f in missing]},
                        "header": {"type": ["string", "null"]},
                    },
                    "required": ["field", "header"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["matches"],
        "additionalProperties": False,
    }
    result = claude.ask_json(
        "You map spreadsheet columns to a target schema. Only match a header when "
        "the sample values clearly fit the field. Use null when nothing fits. "
        "Never use a header twice.",
        f"Target fields still unmatched:\n{fields_txt}\n\n"
        f"Unused source headers with sample rows (CSV):\n{sample}",
        schema_json,
        max_tokens=2000,
    )
    if not result:
        return mapping
    for m in result.get("matches", []):
        h = m.get("header")
        if h in free and not mapping.get(m["field"]) and h not in mapping.values():
            mapping[m["field"]] = h
    return mapping


def mapping_file(kit: str, table: str) -> Path:
    return MAPPINGS_DIR / f"{kit}.{table}.json"


def load_saved_mapping(kit: str, table: str, headers: list[str]) -> dict | None:
    p = mapping_file(kit, table)
    if not p.exists():
        return None
    m = json.loads(p.read_text())
    # only reuse if every mapped header still exists in this file
    if all(v is None or v in headers for v in m.values()):
        return m
    return None


def save_mapping(kit: str, table: str, mapping: dict) -> Path:
    MAPPINGS_DIR.mkdir(exist_ok=True)
    p = mapping_file(kit, table)
    p.write_text(json.dumps(mapping, indent=2))
    return p


def propose_mapping(
    df: pd.DataFrame, schema: list[Field], kit: str | None = None,
    table: str | None = None, use_claude: bool = True,
) -> dict[str, str | None]:
    headers = list(df.columns)
    if kit and table:
        saved = load_saved_mapping(kit, table, headers)
        if saved is not None:
            return {f.name: saved.get(f.name) for f in schema}
    mapping = _rule_mapping(headers, schema)
    if use_claude:
        try:
            mapping = _claude_mapping(df, schema, mapping)
        except Exception as e:  # keep importing even if the API call fails
            print(f"[importer] Claude mapping skipped: {e}", file=sys.stderr)
    return mapping


# ------------------------------------------------------------------ coercion
_TRUE = {"y", "yes", "true", "t", "1", "x", "checked"}


def _coerce(s: pd.Series, dtype: str) -> pd.Series:
    if dtype in ("float", "int"):
        cleaned = s.astype(str).str.replace(r"[,$\s]", "", regex=True).replace({"": None, "nan": None, "None": None})
        out = pd.to_numeric(cleaned, errors="coerce")
        return out.round().astype("Int64") if dtype == "int" else out.astype(float)
    if dtype == "date":
        return pd.to_datetime(s, errors="coerce", format="mixed")
    if dtype == "bool":
        return s.astype(str).str.strip().str.lower().isin(_TRUE)
    return s.astype("string").str.strip()


def apply_mapping(df: pd.DataFrame, schema: list[Field], mapping: dict):
    """Return (clean_df, issues). clean_df has exactly the canonical columns."""
    out = pd.DataFrame(index=df.index)
    issues: list[str] = []
    for f in schema:
        src = mapping.get(f.name)
        if src and src in df.columns:
            col = _coerce(df[src], f.dtype)
            bad = col.isna() & df[src].notna() & (df[src].astype(str).str.strip() != "")
            if bad.any() and f.dtype != "str":
                issues.append(f"{f.name}: {int(bad.sum())} value(s) in '{src}' could not be read as {f.dtype}")
            out[f.name] = col
        elif f.required and f.default is None:
            issues.append(f"MISSING required field '{f.name}' ({f.description})")
            out[f.name] = None
        else:
            out[f.name] = _coerce(pd.Series([f.default] * len(df), index=df.index), f.dtype) if f.default is not None else None
        if f.default is not None:
            if f.dtype == "bool":
                pass
            else:
                out[f.name] = out[f.name].fillna(f.default)
    return out.reset_index(drop=True), issues


def load(kit: str, table: str, schema: list[Field], src, use_claude: bool = True, save: bool = True):
    """One call: read, map (saved, rules, then Claude), coerce. Returns (df, mapping, issues)."""
    raw = read_table(src)
    mapping = propose_mapping(raw, schema, kit, table, use_claude)
    if save:
        save_mapping(kit, table, mapping)
    df, issues = apply_mapping(raw, schema, mapping)
    return df, mapping, issues


if __name__ == "__main__":  # python -m common.importer <kit> <table> <file>
    import importlib

    kit, table, path = sys.argv[1:4]
    schemas = importlib.import_module(f"kits.{kit}.schema").SCHEMAS
    df, mapping, issues = load(kit, table, schemas[table], path)
    print(json.dumps(mapping, indent=2))
    print("\n".join(issues) or "No issues.")
    print(df.head().to_string())
    print(f"\nSaved mapping to {mapping_file(kit, table)}")
