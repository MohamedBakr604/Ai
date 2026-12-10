"""Run from the project root:  python -m pytest src/tests -q"""
import sys, pathlib
SRC_DIR = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC_DIR))
sys.path.insert(0, str(SRC_DIR / "matching"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd, pytest

from matching_core import *
from us68_recommendations import recommend_projects
from us69_missing_member import *
import us69_missing_member as m69
from us70_feedback import *
from test_us67_us68 import make_data, POOL


@pytest.fixture(scope="module")
def D():
    return make_data()


def _lead(devs, members, teams):
    lead = members[(members.role == "Lead") & (members.member_status == "Active")]
    return lead.iloc[0].developer_id, lead.iloc[0].team_id


# ================================================================ US-69
def test_happy_path(D):                                                  # AC1, AC10, AC16
    devs, teams, members, projects, inter, cands = D
    lead_id, team_id = _lead(devs, members, teams)
    res = None
    for _, proj in eligible_projects(team_id, projects, inter).iterrows():       # first project that has missing skills + candidates
        res = analyze(lead_id, team_id, {"type": "project", "project_id": proj.project_id}, devs, teams, members, cands, projects, inter)
        if res["error"] is None and len(res["items"]):
            break
    assert len(res["items"]) > 0
    assert res["error"] is None
    assert res["covered_count"] + len(res["missing"]) == res["total"] == len(proj.required_skills)
    assert res["summary_en"] == f"Your team covers {res['covered_count']} of {res['total']} skills"
    it = res["items"]
    active = set(members[(members.team_id == team_id) & (members.member_status == "Active")].developer_id)
    assert len(it) <= 20 and it.page.max() <= 2 and it.score.is_monotonic_decreasing
    assert not set(it.developer_id) & (active | {lead_id})
    assert all(len(c) >= 1 for c in it.covers) and all(set(c) <= set(res["missing"]) for c in it.covers)
    ok = devs.set_index("developer_id")
    assert (ok.loc[it.developer_id, "account_status"] == "Active").all() and (ok.loc[it.developer_id, "completion_pct"] >= 90).all()
    assert ok.loc[it.developer_id, "appear_in_recs"].all()               # AC19 opted out never appear


def test_who_can_use(D):                                                 # AC2, AC3, AC4
    devs, teams, members, projects, inter, cands = D
    lead_id, team_id = _lead(devs, members, teams)
    tgt = {"type": "skills", "skills": ["react"]}
    member = members[(members.team_id == team_id) & (members.role == "Member")].iloc[0].developer_id
    assert analyze(member, team_id, tgt, devs, teams, members, cands, projects, inter)["error"] == "not_lead"
    full = pd.concat([members, pd.DataFrame([{"team_id": team_id, "developer_id": f"X{i}", "role": "Member", "member_status": "Active"} for i in range(12)])])
    assert analyze(lead_id, team_id, tgt, devs, teams, full, cands, projects, inter)["error"] == "team_full"
    solo = members[~((members.team_id == team_id) & (members.role == "Member"))]
    assert analyze(lead_id, team_id, tgt, devs, teams, solo, cands, projects, inter)["error"] is None
    dis = teams.copy(); dis.loc[dis.team_id == team_id, "team_status"] = "Disbanded"
    assert analyze(lead_id, team_id, tgt, devs, dis, members, cands, projects, inter)["error"] == "team_disbanded"


def test_target_validation_and_not_saved(D):                             # AC5, AC6, AC7
    devs, teams, members, projects, inter, cands = D
    lead_id, team_id = _lead(devs, members, teams)
    a = lambda t: analyze(lead_id, team_id, t, devs, teams, members, cands, projects, inter)
    assert a({"type": "skills", "skills": []})["error"] == "nothing_chosen"
    assert a({})["error"] == "nothing_chosen"
    assert a({"type": "skills", "skills": list("abcdef")})["error"] == "too_many_skills"
    snap = (members.copy(), inter.copy(), projects.copy())
    assert a({"type": "skills", "skills": ["react", "python", "sql"]})["error"] is None
    assert snap[0].equals(members) and snap[1].equals(inter) and snap[2].equals(projects)    # nothing saved
    closed = projects[projects.status == "Closed"].iloc[0].project_id
    assert a({"type": "project", "project_id": closed})["error"] == "project_closed"
    indiv = projects[(projects.status == "Open") & (projects.accepts == "individuals")].iloc[0].project_id
    assert a({"type": "project", "project_id": indiv})["error"] == "project_closed"
    open_p = projects[(projects.status == "Open") & projects.accepts.isin(["both", "teams"])].iloc[0].project_id
    applied = pd.DataFrame([{"project_id": open_p, "candidate_id": team_id, "status": "Applied"}])
    assert a({"type": "project", "project_id": open_p})["error"] is None
    assert analyze(lead_id, team_id, {"type": "project", "project_id": open_p}, devs, teams, members, cands, projects, applied)["error"] == "project_closed"
    assert open_p not in set(eligible_projects(team_id, projects, applied).project_id)


def test_coverage_rules(D):                                              # AC8, AC10
    devs, teams, members, projects, inter, cands = D
    lead_id, team_id = _lead(devs, members, teams)
    team_ids = members[members.team_id == team_id].developer_id
    team_sk = set().union(*cands[cands.candidate_id.isin(team_ids)].skills)
    sk = next(s for s in POOL if s not in team_sk)                        # a skill nobody in the team has
    tgt = {"type": "skills", "skills": [sk]}
    base = analyze(lead_id, team_id, tgt, devs, teams, members, cands, projects, inter)
    assert base["missing"] == [sk] and len(base["items"]) > 0
    top = base["items"].developer_id.iloc[0]                              # best candidate for that skill
    inv = pd.DataFrame([{"team_id": team_id, "developer_id": top, "status": "Pending"}])
    r = analyze(lead_id, team_id, tgt, devs, teams, members, cands, projects, inter, invitations=inv)
    assert sk in r["missing"]                                             # a pending invitation does not cover the skill
    assert top not in set(r["items"].developer_id)                        # and he disappears from the list
    # a member who LEFT does not cover either: give the skill to a member, then mark him Left
    giver = members[(members.team_id == team_id) & (members.role == "Member")].iloc[0].developer_id
    d2 = devs.copy(); i = d2.index[d2.developer_id == giver][0]
    d2.at[i, "skills_list"] = list(d2.at[i, "skills_list"]) + [sk]
    c2 = build_candidate_table(d2, teams, members)
    assert analyze(lead_id, team_id, tgt, d2, teams, members, c2, projects, inter)["missing"] == []      # active member covers
    left = members.copy(); left.loc[(left.team_id == team_id) & (left.developer_id == giver), "member_status"] = "Left"
    c3 = build_candidate_table(d2, teams, left)
    assert analyze(lead_id, team_id, tgt, d2, teams, left, c3, projects, inter)["missing"] == [sk]       # left -> missing again


def test_all_covered_and_no_candidate(D):                                # AC9, AC17
    devs, teams, members, projects, inter, cands = D
    lead_id, team_id = _lead(devs, members, teams)
    mine = set(cands[cands.candidate_id == lead_id].iloc[0].skills)
    r = analyze(lead_id, team_id, {"type": "skills", "skills": [sorted(mine)[0]]}, devs, teams, members, cands, projects, inter)
    assert r["missing"] == [] and r["message_en"] == "Your team already covers all the required skills" and r["cta"] == "View Recommended Projects"
    r = analyze(lead_id, team_id, {"type": "skills", "skills": ["cobol"]}, devs, teams, members, cands, projects, inter)
    assert r["missing"] == ["cobol"] and len(r["items"]) == 0 and r["cta"] == "Search Developers"


def _two_devs(D, **b_over):
    devs, teams, members, projects, inter, cands = D
    base = devs.iloc[[0]].copy()
    a, b = base.copy(), base.copy()
    a["developer_id"], b["developer_id"] = "DA", "DB"
    a["skills_list"] = [["alpha", "beta"]]; b["skills_list"] = [["alpha", "zzz"]]
    for df in (a, b):
        df["account_status"] = "Active"; df["completion_pct"] = 100; df["appear_in_recs"] = True
        df["availability"] = "Available"; df["active_projects"] = 0
    for k, v in b_over.items(): b[k] = v
    return pd.concat([devs, a, b], ignore_index=True)


def test_ranking_and_fairness(D):                                        # AC11, AC12, AC15
    devs, teams, members, projects, inter, cands = D
    lead_id, team_id = _lead(devs, members, teams)
    d2 = _two_devs(D)
    c2 = build_candidate_table(d2, teams, members)
    r = analyze(lead_id, team_id, {"type": "skills", "skills": ["alpha", "beta"]}, d2, teams, members, c2, projects, inter)
    s = r["items"].set_index("developer_id")["score"]
    assert s["DA"] > s["DB"]                                             # covers 2/2 vs 1/2
    assert r["items"].equals(analyze(lead_id, team_id, {"type": "skills", "skills": ["alpha", "beta"]}, d2, teams, members, c2, projects, inter)["items"])
    # same skills etc. but different name/gender/country -> same score
    d3 = _two_devs(D, name="Totally Different", gender="F" if devs.iloc[0].gender == "M" else "M", country="US")
    d3.loc[d3.developer_id == "DB", "skills_list"] = pd.Series([["alpha", "beta"]], index=d3.index[d3.developer_id == "DB"])
    c3 = build_candidate_table(d3, teams, members)
    s3 = analyze(lead_id, team_id, {"type": "skills", "skills": ["alpha", "beta"]}, d3, teams, members, c3, projects, inter)["items"].set_index("developer_id")["score"]
    assert s3["DA"] == s3["DB"]
    # unavailable / at limit stay in the list with a lower score + mark (AC11)
    d4 = _two_devs(D, availability="Unavailable", skills_list=[["alpha", "beta"]])
    d4.loc[d4.developer_id == "DB", "skills_list"] = pd.Series([["alpha", "beta"]], index=d4.index[d4.developer_id == "DB"])
    c4 = build_candidate_table(d4, teams, members)
    r4 = analyze(lead_id, team_id, {"type": "skills", "skills": ["alpha", "beta"]}, d4, teams, members, c4, projects, inter)["items"].set_index("developer_id")
    assert r4.loc["DB", "score"] < r4.loc["DA", "score"] and "Unavailable" in r4.loc["DB", "marks"]


def test_invite_check_and_quality_formula(D):                            # AC13
    devs, teams, members, projects, inter, cands = D
    inv = pd.DataFrame([{"team_id": "T001", "developer_id": "D0001", "status": "Pending"}])
    assert invite_check("T001", "D0001", inv)[0] == "already_invited"
    assert invite_check("T001", "D0002", inv)[0] is None
    sc = score_candidates({"required_skills": ["react"], "preferred_skills": [], "required_years": 1}, cands[cands.candidate_type == "Developer"])
    mine = m69._quality(sc["verified"], sc["portfolio"], sc["completion_pct"])
    assert np.allclose(mine, sc["factor_quality"])                       # same quality formula as matching_core


# ================================================================ US-70
def _svc():
    t = [1000.0]
    return FeedbackService(clock=lambda: t[0]), t


def test_good_bad_replace_remove():                                      # AC1-AC4
    f, t = _svc()
    assert f.submit("C1", "us66", "P1", "D1", "good").ok
    assert f.my_feedback("C1", "us66", "P1", "D1")["value"] == "good" and f.hidden_ids("P1") == set()
    r = f.submit("C1", "us66", "P1", "D1", "bad", reason="skills", comment="  not   enough react ")
    assert r.ok and r.hidden and r.message_en == "Thanks for your feedback. We will hide this match"
    row = f.my_feedback("C1", "us66", "P1", "D1")
    assert row["value"] == "bad" and row["comment"] == "not enough react" and f.hidden_ids("P1") == {"D1"}
    assert f.submit("C1", "us66", "P1", "D1", "good").ok and f.my_feedback("C1", "us66", "P1", "D1")["reason"] is None   # replace drops old reason
    assert f.remove("C1", "us66", "P1", "D1") and f.my_feedback("C1", "us66", "P1", "D1") is None
    assert f.submit("C1", "us66", "P1", "D2", "bad").ok and f.my_feedback("C1", "us66", "P1", "D2")["reason"] is None    # AC3 skip reason


def test_validation():                                                   # AC5, AC6
    f, t = _svc()
    assert f.submit("C1", "us66", "P1", "D1", "bad", comment="x" * 301).code == "comment_too_long"
    assert f.submit("C1", "us66", "P1", "D1", "bad", comment="x" * 300).ok
    f.submit("C1", "us66", "P1", "D3", "bad", comment="     ")
    assert f.my_feedback("C1", "us66", "P1", "D3")["comment"] is None
    assert f.submit("C1", "us66", "P1", "D1", "bad", reason="because").code == "invalid_reason"
    assert f.submit("C1", "us69", "T1", "D1", "bad", reason="budget").code == "invalid_reason"        # Team Lead does not pay
    f.submit("C1", "us66", "P1", "D4", "bad", comment="<script>x()</script>call me https://evil.com ok <b>now</b>")
    assert f.my_feedback("C1", "us66", "P1", "D4")["comment"] == "call me ok now"


def test_undo_and_show_again():                                          # AC7, AC8
    f, t = _svc()
    f.submit("D1", "us68", "D1", "P1", "bad")
    t[0] += 5
    assert f.undo("D1", "us68", "D1", "P1").ok and f.hidden_ids("D1") == set()
    f.submit("D1", "us68", "D1", "P2", "bad", reason="skills")
    t[0] += 11
    assert f.undo("D1", "us68", "D1", "P2").code == "undo_failed"
    assert len(f.hidden_items("D1")) == 1
    assert f.show_again("D1", "us68", "D1", "P2") and f.hidden_ids("D1") == set()


def test_scope():                                                        # AC9, AC10
    f, t = _svc()
    f.submit("C1", "us66", "A", "D1", "bad")
    assert "D1" in f.hidden_ids("A") and "D1" not in f.hidden_ids("B")             # same client, other project
    f.submit("L1", "us68", "T1", "P1", "bad")                                        # team lead for his team
    assert "P1" in f.hidden_ids("T1") and "P1" not in f.hidden_ids("L1")             # 'For Me' still shows it
    assert "D1" not in f.hidden_ids("T1")                                            # other users unaffected


def test_not_interested_is_negative_feedback_and_works_with_us68(D):    # AC11
    devs, teams, members, projects, inter, cands = D
    dev_id = devs[(devs.account_status == "Active") & (devs.completion_pct >= 90)].developer_id.iloc[0]
    f, t = _svc()
    base = recommend_projects(dev_id, projects, cands, devs, teams, members, inter, hidden=f)
    pid = base["items"].project_id.iloc[0]
    assert f.not_interested(dev_id, dev_id, pid).ok
    assert f.my_feedback(dev_id, "us68", dev_id, pid)["reason"] == "not_interested"
    after = recommend_projects(dev_id, projects, cands, devs, teams, members, inter, hidden=f)
    assert pid not in set(after["items"].project_id)                                   # US-70 feeds US-68
    f.undo(dev_id, "us68", dev_id, pid)
    assert pid in set(recommend_projects(dev_id, projects, cands, devs, teams, members, inter, hidden=f)["items"].project_id)


def test_privacy_admin_and_no_score_effect(D):                           # AC12, AC13
    devs, teams, members, projects, inter, cands = D
    f, t = _svc()
    f.submit("C1", "us66", "P1", "D1", "bad", reason="skills", comment="secret")
    f.submit("C2", "us66", "P1", "D2", "good")
    tot = f.admin_totals()
    assert "comment" not in tot.columns and "giver_id" not in tot.columns and tot["count"].sum() == 2
    assert "comment" not in f.to_dataframe().columns and f.positive_share("us66") == 0.5
    proj = projects[projects.status == "Open"].iloc[0].to_dict()
    before = rank_matches(proj, cands, inter)
    f.submit(proj["owner_user_id"], "us66", proj["project_id"], "D0001", "bad")
    assert rank_matches(proj, cands, inter)[["candidate_id", "score"]].equals(before[["candidate_id", "score"]])


def test_events_limits_failure_retention():                              # AC14, AC15, AC16, AC17, AC18
    f, t = _svc()
    f.record_event("D1", "us68", "D1", "P1", "opened"); f.record_event("D1", "us68", "D1", "P1", "bogus")
    assert list(f.events_dataframe().event) == ["opened"]
    for i in range(60):
        assert f.submit("U", "us66", "P", f"D{i}", "good").ok
    assert f.submit("U", "us66", "P", "D99", "good").code == "too_many"
    assert f.submit("U", "us66", "P", "D99", "good", comment="x").code == "too_many"
    t[0] += 3601
    assert f.submit("U", "us66", "P", "D99", "good").ok
    assert f.submit("S", "us66", "P", "D1", "good", account_status="Suspended").code == "suspended"
    f.fail_next_save = True
    r = f.submit("U2", "us66", "P", "D1", "bad")
    assert r.code == "save_failed" and not r.hidden and f.hidden_ids("P") == set()
    f.submit("W", "us66", "P", "D5", "bad", comment="old comment")
    t[0] += 366 * 86400
    assert f.purge_old_comments() == 1 and f.to_dataframe(include_comments=True).query("giver_id == 'W'")["comment"].isna().all()
    f.submit("X", "us66", "P", "D6", "bad", comment="mine")
    assert f.delete_user_data("X") == 1 and len(f.to_dataframe()) > 0
