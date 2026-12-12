"""Unique people per ZIP from de-identified visits (Link2Feed-style).

Each person is a random key, so we can count people once rather than visits
without anyone's name. Counts under the small-cell limit are shown as "<N"
in anything meant to be shared.
"""
from __future__ import annotations

import pandas as pd

from .checks import cfg


def unique_people(visits: pd.DataFrame, start: str, end: str, by: str = "home_zip") -> pd.DataFrame:
    v = visits[(visits["visit_date"] >= pd.Timestamp(start)) & (visits["visit_date"] <= pd.Timestamp(end))].copy()
    v["person_key"] = v["person_key"].fillna("").astype(str)
    named = v[(v["person_key"] != "") & ~v["anonymous_visit"].astype(bool)]
    if by == "home_zip":
        v["home_zip"] = v["home_zip"].fillna("").replace("", "unknown")
        named = named.assign(home_zip=named["home_zip"].fillna("").replace("", "unknown"))
    g = v.groupby(by).agg(visits=("visit_date", "size"), anonymous_visits=("anonymous_visit", "sum"))
    g["unique_people"] = named.groupby(by)["person_key"].nunique()
    g = g.fillna(0).astype(int)
    g["visits_per_person"] = (g["visits"] - g["anonymous_visits"]) / g["unique_people"].where(g["unique_people"] > 0)
    return g.sort_values("unique_people", ascending=False).reset_index()


def suppress(df: pd.DataFrame, cols=("visits", "anonymous_visits", "unique_people")) -> pd.DataFrame:
    n = cfg()["small_cell"]
    out = df.copy()
    for c in cols:
        if c in out:
            out[c] = [f"<{n}" if 0 < x < n else f"{x:,}" for x in out[c]]
    if "visits_per_person" in out:
        out["visits_per_person"] = out["visits_per_person"].map(lambda x: "" if pd.isna(x) else f"{x:.1f}")
    return out


def headline(visits: pd.DataFrame, start: str, end: str) -> dict:
    v = visits[(visits["visit_date"] >= pd.Timestamp(start)) & (visits["visit_date"] <= pd.Timestamp(end))]
    keys = v["person_key"].fillna("").astype(str)
    return {"visits": len(v), "unique_people": keys[keys != ""].nunique(),
            "anonymous": int(v["anonymous_visit"].astype(bool).sum()), "partners": v["partner_id"].nunique()}
