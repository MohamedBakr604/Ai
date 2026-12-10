"""
us69_missing_member.py  -  DEVSYNC-US-69  Recommend Missing Team Member
Built on matching_core (same candidate table, same fairness rule as US-66/US-68):
only skills, years, availability and profile quality are read - never name, photo, gender, age, nationality, country.
The analysis is calculated on click and NOT saved (pure function: nothing is written anywhere).
"""
import numpy as np
import pandas as pd

from matching_core import PAGE_SIZE, QUALITY_W, PORTFOLIO_CAP
from us68_recommendations import _active_member_ids

MAX_TEAM_MEMBERS = 10
MAX_SKILLS = 5
MAX_RESULTS = 20
WEIGHTS = {"coverage": 60, "availability": 20, "experience": 10, "quality": 10}     # fixed in v1.0 (story)
EXPERIENCE_CAP_YEARS = 10      # my assumption: the story gives no target years when the target is a list of skills

MSG = {   # code: (EN, AR) - copied from the story
    "not_lead": ("Only the Team Lead can use this feature", "يمكن لقائد الفريق فقط استخدام هذه الميزة"),
    "team_full": ("Your team has reached the maximum number of members", "وصل فريقك إلى الحد الأقصى لعدد الأعضاء"),
    "nothing_chosen": ("Choose a project or at least one skill", "اختر مشروعًا أو مهارة واحدة على الأقل"),
    "too_many_skills": ("You can choose up to 5 skills", "يمكنك اختيار 5 مهارات كحد أقصى"),
    "project_closed": ("This project is no longer open", "لم يعد هذا المشروع مفتوحًا"),
    "all_covered": ("Your team already covers all the required skills", "يغطي فريقك جميع المهارات المطلوبة"),
    "no_candidate": ("No developers cover the missing skills yet. Try again later or search by hand",
                     "لا يوجد مطورون يغطون المهارات الناقصة حاليًا. حاول لاحقًا أو ابحث يدويًا"),
    "already_invited": ("This developer already has a pending invitation", "لدى هذا المطور دعوة معلقة بالفعل"),
    "analysis_failed": ("The analysis could not be completed. Please try again later", "تعذر إكمال التحليل، يرجى المحاولة لاحقًا"),
    # NOT in the story (my additions):
    "team_disbanded": ("This team is disbanded", "تم حل هذا الفريق"),
    "team_not_found": ("Team not found", "الفريق غير موجود"),
    "unknown_skill": ("Choose skills from the platform list", "اختر المهارات من قائمة المنصة"),
}


def _m(code, **kw):
    en, ar = MSG[code]
    return en.format(**kw), ar.format(**kw)


def _error(code, **extra):
    en, ar = _m(code)
    return {"error": code, "message_en": en, "message_ar": ar, "items": pd.DataFrame(), **extra}


def _quality(verified, portfolio, completion_pct):
    """Same formula as matching_core (a test checks that they never drift apart)."""
    return (QUALITY_W["verified"] * verified
            + QUALITY_W["portfolio"] * np.minimum(portfolio / PORTFOLIO_CAP, 1.0)
            + QUALITY_W["complete"] * completion_pct / 100.0)


# ------------------------------------------------------------------ who can use it
def check_can_use(lead_id, team_id, teams, members):
    t = teams[teams["team_id"] == team_id]
    if t.empty:
        return "team_not_found"
    if t.iloc[0]["team_status"] == "Disbanded":
        return "team_disbanded"
    active = members[(members["team_id"] == team_id) & (members["member_status"] == "Active")]
    if not ((active["developer_id"] == lead_id) & (active["role"] == "Lead")).any():
        return "not_lead"
    if len(active) >= MAX_TEAM_MEMBERS:
        return "team_full"
    return None          # a team with 1 member (not Active) CAN use it (AC4)


def eligible_projects(team_id, projects, interactions):
    """Dropdown of the finder: Open, accepts teams, not applied to, not rejected for."""
    out = projects[(projects["status"] == "Open") & projects["accepts"].isin(["both", "teams"])]
    gone = set(interactions.loc[(interactions["candidate_id"] == team_id) &
                                interactions["status"].isin(["Applied", "Rejected"]), "project_id"])
    return out[~out["project_id"].isin(gone)]


def invite_check(team_id, developer_id, invitations):
    """Used when 'Invite to Team' is clicked on a list that was drawn earlier (AC13)."""
    if invitations is not None and len(invitations):
        hit = invitations[(invitations["team_id"] == team_id) & (invitations["developer_id"] == developer_id)
                          & (invitations["status"] == "Pending")]
        if len(hit):
            return "already_invited", *_m("already_invited")
    return None, None, None


# ------------------------------------------------------------------ main
def _resolve_target(target, team_id, projects, interactions, skill_catalog):
    """Returns (skills_display_list, error_code)."""
    kind = (target or {}).get("type")
    if kind == "project":
        pid = target.get("project_id")
        ok = eligible_projects(team_id, projects, interactions)
        row = ok[ok["project_id"] == pid]
        if row.empty:
            return None, "project_closed"
        skills = list(row.iloc[0]["required_skills"])
        return (skills, None) if skills else (None, "nothing_chosen")
    if kind == "skills":
        seen, skills = set(), []
        for s in target.get("skills") or []:
            s = str(s).strip()
            if s and s.lower() not in seen:
                seen.add(s.lower()); skills.append(s)
        if not skills:
            return None, "nothing_chosen"
        if len(skills) > MAX_SKILLS:
            return None, "too_many_skills"
        if skill_catalog is not None and any(s.lower() not in skill_catalog for s in skills):
            return None, "unknown_skill"
        return skills, None
    return None, "nothing_chosen"


def analyze(lead_id, team_id, target, devs, teams, members, candidates, projects, interactions,
            invitations=None, skill_catalog=None):
    """
    target = {"type": "project", "project_id": "P001"}  or  {"type": "skills", "skills": ["react", "node.js"]}
    `candidates` = matching_core.build_candidate_table(...)
    `invitations` (optional DataFrame): team_id, developer_id, status   (US-19 - pending ones are excluded)
    """
    try:
        err = check_can_use(lead_id, team_id, teams, members)
        if err:
            return _error(err)
        skills, err = _resolve_target(target, team_id, projects, interactions, skill_catalog)
        if err:
            return _error(err)

        # ---- covered / missing: ACTIVE members only; pending invitations and members who left do not count (AC8)
        names = devs.set_index("developer_id")["name"].to_dict()
        member_skills = {}
        for d in _active_member_ids(team_id, devs, members):
            row = candidates[candidates["candidate_id"] == d]
            if len(row):
                member_skills[d] = row.iloc[0]["skills"]
        covered, missing = [], []
        for s in skills:
            who = [names.get(d, d) for d, sk in member_skills.items() if s.lower() in sk]
            (covered if who else missing).append({"skill": s, "members": who} if who else s)
        a, b = len(covered), len(skills)
        out = {"error": None, "target_skills": skills, "covered": covered, "missing": missing,
               "covered_count": a, "total": b,
               "summary_en": f"Your team covers {a} of {b} skills", "summary_ar": f"يغطي فريقك {a} من {b} مهارة",
               "analyzed_at": pd.Timestamp.now(tz="UTC")}

        if not missing:                                              # AC9
            out["message_en"], out["message_ar"] = _m("all_covered")
            out["cta"] = "View Recommended Projects"                 # -> US-68
            out["items"] = pd.DataFrame()
            return out

        # ---- who can appear (AC10): eligible = Active + complete profile + 'Appear in recommendations'
        active_ids = set(members.loc[(members["team_id"] == team_id) & (members["member_status"] == "Active"), "developer_id"])
        pending = set() if invitations is None or not len(invitations) else set(
            invitations.loc[(invitations["team_id"] == team_id) & (invitations["status"] == "Pending"), "developer_id"])
        pool = candidates[(candidates["candidate_type"] == "Developer") & candidates["eligible"]]
        pool = pool[~pool["candidate_id"].isin(active_ids | pending | {lead_id})].copy()   # developers of OTHER teams may appear

        miss_l = {s.lower() for s in missing}
        pool["n_cover"] = pool["skills"].map(lambda s: len(miss_l & s))
        pool = pool[pool["n_cover"] > 0].copy()                      # covers no missing skill -> does not appear

        if pool.empty:                                               # AC17
            out["items"] = pd.DataFrame()
            out["message_en"], out["message_ar"] = _m("no_candidate")
            out["cta"] = "Search Developers"
            return out

        W = WEIGHTS
        pool["coverage"] = pool["n_cover"] / len(missing)
        pool["experience"] = pool["years"].clip(lower=0, upper=EXPERIENCE_CAP_YEARS) / EXPERIENCE_CAP_YEARS
        pool["quality"] = _quality(pool["verified"], pool["portfolio"], pool["completion_pct"])
        pool["score"] = (W["coverage"] * pool["coverage"] + W["availability"] * pool["avail_factor"]
                         + W["experience"] * pool["experience"] + W["quality"] * pool["quality"]).round().astype(int)

        pool = (pool.sort_values(["score", "updated_at", "candidate_id"], ascending=[False, False, True])
                    .head(MAX_RESULTS).reset_index(drop=True))
        pool["covers"] = pool["skills"].map(lambda s: [m for m in missing if m.lower() in s])

        def marks(r):
            m = []
            if r["verified"] >= 1.0: m.append("Verified")
            if r["unavailable"]: m.append("Unavailable")
            if r["at_limit"]: m.append("At the limit of projects")
            return m

        items = pd.DataFrame({
            "rank": np.arange(1, len(pool) + 1),
            "page": (np.arange(len(pool))) // PAGE_SIZE + 1,
            "developer_id": pool["candidate_id"], "name": pool["name"],
            "covers": pool["covers"], "score": pool["score"],
            "availability": np.where(pool["unavailable"], "Unavailable", "Available"),
            "years": pool["years"], "marks": pool.apply(marks, axis=1), "can_invite": True,
        })
        out["items"] = items
        return out
    except Exception as e:                                           # AC18
        res = _error("analysis_failed")
        res["detail"] = repr(e)
        return res


def get_page(result, page=1):
    it = result["items"]
    return it[it["page"] == page] if len(it) else it
