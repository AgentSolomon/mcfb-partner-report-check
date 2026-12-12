from kits.partner_reports import checks


def test_scores_against_answer_key():
    p = checks.load_pack()
    f = checks.run_checks(p, "2026-11")
    s = checks.score(f, p.answer_key)
    assert s["caught"] == 15
    assert len(s["extra"]) == 0


def test_every_flag_has_a_reason_and_action():
    p = checks.load_pack()
    f = checks.run_checks(p, "2026-11")
    assert (f["why_it_matters"].str.len() > 0).all()
    assert (f["what_to_do"].str.len() > 0).all()


def _mutated(rid, col, val):
    import copy
    p = copy.deepcopy(checks.load_pack())
    p.reports.loc[p.reports.report_id == rid, col] = val
    f = checks.run_checks(p, "2026-11")
    return f[f.report_id == rid]


def test_household_typo_is_not_called_a_swap():
    f = _mutated("R30101", "total_households", 1910)
    assert "Household count too high" in set(f.check)
    assert "swapped" not in " ".join(f.check)


def test_zero_and_negative_counts_are_flagged():
    assert "One count is zero" in set(_mutated("R30101", "total_households", 0).check)
    assert "Impossible count" in set(_mutated("R30101", "veterans", -3).check)


def test_month_formats_do_not_crash():
    assert checks.norm_month("Nov 2026") == "2026-11"
    assert checks.norm_month("11/2026") == "2026-11"
    assert len(_mutated("R30101", "reporting_month", "Nov 2026")) >= 0


def test_check_matcher_auto_matches_are_all_right():
    from kits.check_match import match as M
    s, d, k = M.load()
    r = M.score(M.match(s, d), k)
    assert r["auto"] >= 60 and r["auto_right"] == r["auto"]
    assert r["amount"] == r["n"]


def test_month_over_month_flags_big_swings_only_when_prior_is_loaded():
    import copy
    p = copy.deepcopy(checks.load_pack())
    assert p.prior is None  # the pack has no earlier month, so nothing is compared
    prior = p.reports.copy()
    prior.loc[prior.report_id == "R30101", "total_individuals"] = 200  # made-up: last month 200, now 672
    p.prior = prior
    f = checks.run_checks(p, "2026-11")
    assert list(f[f.check == "Big change from last month"].report_id) == ["R30101"]


def test_receipt_echoes_numbers():
    p = checks.load_pack()
    r = next(p.reports[p.reports.report_id == "R30101"].itertuples())
    assert "households" in checks.receipt(r) and "R30101" in checks.receipt(r)
