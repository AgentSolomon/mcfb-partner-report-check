from kits.partner_reports import checks


def test_scores_against_answer_key():
    p = checks.load_pack()
    f = checks.run_checks(p, "2026-11")
    s = checks.score(f, p.answer_key)
    assert s["caught"] >= 13
    assert len(s["extra"]) == 0


def test_every_flag_has_a_reason_and_action():
    p = checks.load_pack()
    f = checks.run_checks(p, "2026-11")
    assert (f["why_it_matters"].str.len() > 0).all()
    assert (f["what_to_do"].str.len() > 0).all()
