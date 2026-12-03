"""Run:  python -m pytest tests -q     (from the project root)   - uses small synthetic data, no Kaggle file needed"""
import sys, pathlib
SRC_DIR = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC_DIR))
sys.path.insert(0, str(SRC_DIR / "matching"))
import numpy as np, pandas as pd, pytest

from matching_core import *
from us67_weights import *
from us68_recommendations import *
import us68_recommendations as r68

POOL = ["react", "node.js", "python", "django", "sql", "aws", "docker", "figma", "vue", "php", "laravel", "flutter", "css", "html", "git"]
BASE = pd.Timestamp("2024-02-24")


def make_data(seed=1, n_dev=300, n_team=30, n_proj=80):
    rng = np.random.default_rng(seed)
    devs = pd.DataFrame([{
        "developer_id": f"D{i:04d}", "name": f"Developer {i}", "gender": str(rng.choice(["F", "M"])), "country": "EG",
        "skills_list": sorted(rng.choice(POOL, size=int(rng.integers(3, 8)), replace=False).tolist()),
        "years": int(rng.integers(0, 12)), "availability": str(rng.choice(["Available", "Unavailable"], p=[.75, .25])),
        "active_projects": int(rng.choice([0, 1, 2, 3, 4])), "verified": bool(rng.random() < .4),
        "portfolio_items": int(rng.poisson(2.5)), "completion_pct": int(rng.choice([60, 90, 100], p=[.1, .3, .6])),
        "appear_in_recs": bool(rng.random() < .9), "account_status": str(rng.choice(["Active", "Suspended"], p=[.95, .05])),
        "updated_at": BASE - pd.Timedelta(days=int(rng.integers(0, 100))),
    } for i in range(1, n_dev + 1)])
    active = devs.loc[devs.account_status == "Active", "developer_id"].to_numpy()
    teams, members = [], []
    for t in range(1, n_team + 1):
        tid = f"T{t:03d}"
        teams.append({"team_id": tid, "name": f"Team {t}", "team_status": "Active", "appear_in_recs": True,
        "updated_at": BASE - pd.Timedelta(days=3)})
        for j, d in enumerate(rng.choice(active, size=int(rng.integers(2, 5)), replace=False)):
            members.append({"team_id": tid, "developer_id": str(d), "role": "Lead" if j == 0 else "Member", "member_status": "Active"})
    teams, members = pd.DataFrame(teams), pd.DataFrame(members)
    projs = []
    for k in range(n_proj):
        sk = rng.choice(POOL, size=int(rng.integers(3, 7)), replace=False).tolist()
        projs.append({"project_id": f"P{k:03d}", "title": f"Job {k}", "required_skills": sk[:3], "preferred_skills": sk[3:],
                      "required_years": int(rng.choice([1, 2, 3, 5])), "owner_user_id": f"C{int(rng.integers(1, 50)):04d}",
                      "status": "Open" if rng.random() < .9 else "Closed", "accepts": str(rng.choice(["both", "individuals", "teams"], p=[.6, .2, .2])),
                      "budget_type": "fixed", "budget": 500.0, "hourly_low": np.nan, "hourly_high": np.nan,
                      "published_date": pd.Timestamp("2024-02-01", tz="UTC") + pd.Timedelta(hours=k), "description_body": "x" * 400})
    projects = pd.DataFrame(projs)
    interactions = pd.DataFrame(columns=["project_id", "candidate_id", "status"])
    cands = build_candidate_table(devs, teams, members)
    return devs, teams, members, projects, interactions, cands


@pytest.fixture(scope="module")
def D():
    return make_data()


# ============================================================ US-67
def test_default_weights_valid_and_presets_valid():
    assert validate_weights(DEFAULT_WEIGHTS) == []
    for p in PRESETS.values():
        assert validate_weights(p) == []


@pytest.mark.parametrize("w,code", [
    ({"required": 50, "preferred": 10, "experience": 15, "availability": 15, "quality": 5}, "total_not_100"),   # AC4
    ({"required": 25, "preferred": 20, "experience": 20, "availability": 20, "quality": 15}, "required_too_low"),  # AC5
    ({"required": 52, "preferred": 8, "experience": 15, "availability": 15, "quality": 10}, "invalid_value"),   # AC6
    ({"required": 105, "preferred": 0, "experience": 0, "availability": 0, "quality": 0}, "invalid_value"),
    ({"required": 50, "preferred": 10, "experience": 15, "availability": 15, "quality": 10, "gender": 5}, "factor_not_allowed"),  # AC13
    ({"required": 50, "preferred": 10, "experience": 15, "availability": 15, "quality": 10, "country": 0}, "factor_not_allowed"),
])
def test_validation_errors(w, code):
    assert validate_weights(w)[0][0] == code


def test_apply_flow(D):
    devs, teams, members, projects, inter, cands = D
    proj = projects[projects.status == "Open"].iloc[0]
    svc = WeightsService(clock=lambda: 1000.0)
    owner = proj["owner_user_id"]
    # AC2
    assert svc.open_screen(proj, "someone_else").code == "not_owner"
    closed = projects[projects.status == "Closed"].iloc[0]
    assert svc.open_screen(closed, closed["owner_user_id"]).code == "not_open"
    # AC11 nothing changed
    assert svc.apply(proj, owner, DEFAULT_WEIGHTS).code == "no_change"
    # AC3 + AC7 label
    w = preset_weights("Availability First", svc.platform_default)
    r = svc.apply(proj, owner, w)
    assert r.ok and r.custom and r.label == "Availability First"
    w2 = dict(w, availability=35, quality=15)
    assert svc.apply(proj, owner, w2).label == "Custom"
    # AC8 other project keeps default
    other = projects[projects.status == "Open"].iloc[1]
    assert svc.effective_weights(other["project_id"]) == DEFAULT_WEIGHTS
    # AC10 reset
    assert svc.reset(proj, owner).code == "confirm_reset"
    r = svc.reset(proj, owner, confirmed=True)
    assert r.ok and not r.custom and svc.effective_weights(proj["project_id"]) == DEFAULT_WEIGHTS


def test_admin_default_change(D):                                  # AC9
    devs, teams, members, projects, inter, cands = D
    a, b = projects[projects.status == "Open"].iloc[:2].to_dict("records")
    svc = WeightsService()
    svc.apply(a, a["owner_user_id"], PRESETS["Skills First"])
    new_default = {"required": 40, "preferred": 10, "experience": 20, "availability": 20, "quality": 10}
    svc.set_platform_default(new_default)
    assert svc.effective_weights(a["project_id"]) == PRESETS["Skills First"]    # custom stays
    assert svc.effective_weights(b["project_id"]) == new_default                # default follows


def test_rate_limit_save_failure_concurrency(D):                   # AC15, AC17
    devs, teams, members, projects, inter, cands = D
    proj = projects[projects.status == "Open"].iloc[0].to_dict()
    t = [0.0]
    svc = WeightsService(clock=lambda: t[0])
    owner = proj["owner_user_id"]
    flip = [PRESETS["Skills First"], PRESETS["Availability First"]]
    for i in range(10):
        assert svc.apply(proj, owner, flip[i % 2]).ok
    assert svc.apply(proj, owner, DEFAULT_WEIGHTS).code == "too_many_changes"
    t[0] = 3601
    before = svc.effective_weights(proj["project_id"])
    svc.fail_next_save = True
    r = svc.apply(proj, owner, DEFAULT_WEIGHTS)
    assert r.code == "save_failed" and svc.effective_weights(proj["project_id"]) == before
    assert svc.apply(proj, owner, DEFAULT_WEIGHTS, expected_version=0).code == "project_changed"


def test_weights_change_ranking_and_invites_stay(D):               # AC14, AC16
    devs, teams, members, projects, inter, cands = D
    proj = projects[(projects.status == "Open")].iloc[3].to_dict()
    svc = WeightsService()
    base = svc.ranking(proj, cands, inter)
    assert base.equals(svc.ranking(proj, cands, inter))            # AC16 same data -> same result
    svc.apply(proj, proj["owner_user_id"], PRESETS["Availability First"])
    new = svc.ranking(proj, cands, inter)
    assert not base[["candidate_id", "score"]].equals(new[["candidate_id", "score"]])
    # invitations are separate data: changing weights never touches them
    inter2 = pd.DataFrame([{"project_id": proj["project_id"], "candidate_id": base.candidate_id.iloc[0], "status": "Invited"}])
    before = inter2.copy()
    svc.apply(proj, proj["owner_user_id"], PRESETS["Skills First"])
    svc.ranking(proj, cands, inter2)
    assert inter2.equals(before)


# ============================================================ US-68
def test_score_one_equals_score_candidates(D):                     # AC5 (same score from both sides)
    devs, teams, members, projects, inter, cands = D
    bad = 0
    for proj in projects.head(40).to_dict("records"):
        sc = score_candidates(proj, cands)
        req = {s.lower() for s in proj["required_skills"]}
        pref = {s.lower() for s in proj["preferred_skills"]}
        for _, c in cands.sample(30, random_state=1).iterrows():
            one = score_one(req, pref, proj["required_years"], c)["score"]
            bad += one != sc.loc[c.name, "score"]
    assert bad == 0


def test_same_score_both_sides_and_custom_weights_do_not_leak(D):  # AC5, AC6
    devs, teams, members, projects, inter, cands = D
    dev_id = devs[(devs.account_status == "Active") & (devs.completion_pct >= 90)].developer_id.iloc[0]
    res = recommend_projects(dev_id, projects, cands, devs, teams, members, inter)
    assert res["error"] is None and len(res["items"]) > 0
    top = res["items"].iloc[0]
    proj = projects[projects.project_id == top.project_id].iloc[0].to_dict()
    # client side score with DEFAULT weights
    client = rank_matches(proj, cands.assign(eligible=True), inter)
    row = client[client.candidate_id == dev_id]
    if len(row):
        assert row.score.iloc[0] == top.score
    # a client's custom weights do not change what the developer sees
    svc = WeightsService(); svc.apply(proj, proj["owner_user_id"], PRESETS["Availability First"])
    res2 = recommend_projects(dev_id, projects, cands, devs, teams, members, inter)
    assert res["items"][["project_id", "score"]].equals(res2["items"][["project_id", "score"]])


def test_filters_and_rules(D):                                     # AC1, AC3, AC4, AC9, AC12
    devs, teams, members, projects, inter, cands = D
    dev_id = devs[(devs.account_status == "Active") & (devs.completion_pct >= 90)].developer_id.iloc[0]
    hidden = HiddenStore()
    res = recommend_projects(dev_id, projects, cands, devs, teams, members, inter, hidden)
    it = res["items"]
    assert len(it) <= 30 and it.page.max() <= 3 and (it.score >= 30).all()
    assert it.score.is_monotonic_decreasing
    closed = set(projects[projects.status != "Open"].project_id)
    assert not set(it.project_id) & closed
    assert not (projects.set_index("project_id").loc[it.project_id, "accepts"] == "teams").any()      # AC9
    first = it.project_id.iloc[0]
    hidden.hide(dev_id, first)
    assert first not in recommend_projects(dev_id, projects, cands, devs, teams, members, inter, hidden)["items"].project_id.values
    assert hidden.undo(dev_id, first) and first in recommend_projects(dev_id, projects, cands, devs, teams, members, inter, hidden)["items"].project_id.values
    # applied / invited / rejected disappear
    inter2 = pd.DataFrame([{"project_id": first, "candidate_id": dev_id, "status": s} for s in ["Applied"]])
    assert first not in recommend_projects(dev_id, projects, cands, devs, teams, members, inter2)["items"].project_id.values


def test_undo_window_and_per_team_hiding(D):
    t = [0.0]; h = HiddenStore(clock=lambda: t[0])
    h.hide("D0001", "P1"); h.hide("T001", "P1")
    t[0] = 11
    assert not h.undo("D0001", "P1")                  # after 10 s only from settings
    assert h.hidden_ids("T001") == {"P1"} and h.hidden_ids("T002") == set()


def test_incomplete_profile_and_team_rules(D):                     # AC2, AC7, AC8
    devs, teams, members, projects, inter, cands = D
    low = devs[(devs.account_status == "Active") & (devs.completion_pct < 90)].developer_id.iloc[0]
    assert recommend_projects(low, projects, cands, devs, teams, members, inter)["error"] == "incomplete_profile"
    lead = members[(members.role == "Lead")].merge(devs, on="developer_id")
    lead = lead[(lead.completion_pct >= 90) & (lead.account_status == "Active")].iloc[0]
    modes = available_modes(lead.developer_id, devs, teams, members)
    assert lead.team_id in modes["team"]
    res = recommend_projects(lead.developer_id, projects, cands, devs, teams, members, inter, mode="team", team_id=lead.team_id)
    assert res["error"] is None and (res["items"].apply_form == "DEVSYNC-US-41").all()
    assert not (projects.set_index("project_id").loc[res["items"].project_id, "accepts"] == "individuals").any()
    # a plain member is not a lead
    mem = members[members.role == "Member"].iloc[0]
    assert available_modes(mem.developer_id, devs, teams, members)["team"] == []
    assert recommend_projects(mem.developer_id, projects, cands, devs, teams, members, inter, mode="team")["error"] in ("not_team_lead", "incomplete_profile")
    # team with 1 active member -> not active
    t1 = teams.team_id.iloc[0]
    m2 = members.copy(); m2.loc[(m2.team_id == t1) & (m2.role == "Member"), "member_status"] = "Left"
    c2 = build_candidate_table(devs, teams, m2)
    lead1 = m2[(m2.team_id == t1) & (m2.role == "Lead")].developer_id.iloc[0]
    r = recommend_projects(lead1, projects, c2, devs, teams, m2, inter, mode="team", team_id=t1)
    assert r["error"] in ("team_not_active", "incomplete_profile")


def test_limits(D):                                                # AC11
    devs, teams, members, projects, inter, cands = D
    dev_id = devs[(devs.account_status == "Active") & (devs.completion_pct >= 90)].developer_id.iloc[0]
    pend = pd.DataFrame([{"project_id": f"X{i}", "candidate_id": dev_id, "status": "Applied"} for i in range(5)])
    res = recommend_projects(dev_id, projects, cands, devs, teams, members, pend)
    assert not res["items"].can_apply.any() and "5" in res["items"].apply_blocked_reason.iloc[0][0]


def test_explanation_sums_to_score(D):                             # AC13
    devs, teams, members, projects, inter, cands = D
    for proj in projects.head(30).to_dict("records"):
        for _, c in cands.sample(10, random_state=2).iterrows():
            req = {s.lower() for s in proj["required_skills"]}
            if not (req & c["skills"]):
                continue
            ex = explain_score(proj, c)
            assert sum(ex["shares"].values()) == ex["score"]


def test_fairness(D):                                              # AC14
    devs, teams, members, projects, inter, cands = D
    d2 = devs.copy()
    i = d2.index[0]
    clone = d2.loc[[i]].copy(); clone["developer_id"] = "D9999"; clone["name"] = "Someone Else"; clone["gender"] = "M" if d2.loc[i, "gender"] == "F" else "F"; clone["country"] = "US"
    d3 = pd.concat([d2, clone], ignore_index=True)
    c3 = build_candidate_table(d3, teams, members)
    for p in projects.head(20).to_dict("records"):
        a = c3[c3.candidate_id == d3.loc[i, "developer_id"]].iloc[0]; b = c3[c3.candidate_id == "D9999"].iloc[0]
        req = {s.lower() for s in p["required_skills"]}; pref = {s.lower() for s in p["preferred_skills"]}
        assert score_one(req, pref, p["required_years"], a)["score"] == score_one(req, pref, p["required_years"], b)["score"]
