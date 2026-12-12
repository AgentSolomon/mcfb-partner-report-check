"""Problem 4B: mailed check matcher. Local only; these tests never call Claude."""
from kits.check_match import match as M


def _pack():
    s, d, k = M.load()
    return s.copy(), d, k


def test_trust_check_goes_to_a_person_not_a_new_record():
    s, d, _ = _pack()
    m = M.match(s, d).set_index("scan_id")
    for sid in ("SCAN-0005", "SCAN-0061"):  # FAMILY TRUST checks in the pack
        r = m.loc[sid]
        assert "trust or business" in r["why"]
        assert r["needs_a_person"]
        assert r["confidence"] != "New donor?"


def test_trust_with_one_surname_in_zip_is_a_medium_match():
    s, d, _ = _pack()
    sur = d["display_name"].map(lambda n: (M._people(n) or [("", "")])[0][1])
    counts = (sur + "|" + d["zip"]).value_counts()
    one = next(r for i, r in d.iterrows() if counts[sur[i] + "|" + r["zip"]] == 1 and len(M._people(r["display_name"])) == 1)
    surname = M._people(one["display_name"])[0][1]
    row = s.iloc[[0]].copy()
    row["payer_name_printed"] = f"{surname} FAMILY TRUST"
    row["payer_zip"] = one["zip"]
    for c in ("reply_slip_id_printed", "reply_slip_barcode"):
        row[c] = ""
    r = M.match(row, d).iloc[0]
    assert r["constituent_id"] == one["constituent_id"] and r["confidence"] == "Medium"
    assert r["needs_a_person"]


def test_double_scan_is_held_for_a_person():
    s, d, k = _pack()
    s2 = s.copy()
    s2.loc[len(s2)] = s.iloc[0].tolist()
    s2.loc[len(s2) - 1, "scan_id"] = "SCAN-DUP"
    m = M.match(s2, d).set_index("scan_id")
    assert "double scan" in m.loc["SCAN-DUP", "needs_a_person"]
    assert "double scan" not in m.loc[s.iloc[0]["scan_id"], "needs_a_person"]


def test_queue_rows_show_candidates_and_output_has_no_names():
    s, d, _ = _pack()
    m = M.match(s, d)
    low = m[m["confidence"] == "Low"]
    assert (low["candidates"] != "").all()
    names = set(d["display_name"].str.upper())
    for frame in (m.drop(columns=["why", "needs_a_person"]), M.gift_import(m), M.batch_totals(m)):
        cells = set(frame.astype(str).stack().str.upper())
        assert not (cells & names)


def test_batch_totals_tie_out():
    s, d, _ = _pack()
    m = M.match(s, d)
    b = M.batch_totals(m)
    assert abs(b["total"].sum() - m["amount"].sum()) < 0.005
    assert abs((b["ready_dollars"] + b["for_a_person_dollars"] - b["total"]).abs().max()) < 0.005
    assert b["checks"].sum() == len(m)


def test_thresholds_come_from_config():
    c = M.cfg()
    for k in ("name_similarity", "high_score", "medium_score", "max_candidates"):
        assert k in c
