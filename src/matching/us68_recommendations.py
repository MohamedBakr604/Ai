"""
us68_recommendations.py  -  DEVSYNC-US-68  View Recommended Projects (developer / team-lead side)
Same score as the client sees (US-66, default weights), only the direction is reversed: 1 candidate x many projects.
"""
import time
import numpy as np
import pandas as pd

try:
    from .matching_core import (DEFAULT_WEIGHTS, FACTORS, MIN_SCORE, PAGE_SIZE, MAX_ACTIVE_PROJECTS,
                                MIN_TEAM_ACTIVE, MIN_PROFILE_COMPLETION, score_one)
except ImportError:
    from matching_core import (DEFAULT_WEIGHTS, FACTORS, MIN_SCORE, PAGE_SIZE, MAX_ACTIVE_PROJECTS,
                               MIN_TEAM_ACTIVE, MIN_PROFILE_COMPLETION, score_one)

MAX_RECOMMENDATIONS = 30
PENDING_LIMIT = {"Developer": 5, "Team": 3}      # US-40 / US-41
UNDO_SECONDS = 10
DESC_CHARS = 150

MSG = {   # code: (EN, AR)  - copied from the story
    "incomplete_profile": ("Complete your profile to get project recommendations", "أكمل ملفك الشخصي للحصول على مشاريع مقترحة"),
    "team_not_active": ("Your team needs at least 2 active members to get recommendations", "يحتاج فريقك إلى عضوين نشطين على الأقل للحصول على مشاريع مقترحة"),
    "no_match": ("No projects match your skills right now. Add skills to your profile or check again later", "لا توجد مشاريع مطابقة لمهاراتك حاليًا. أضف مهارات إلى ملفك أو تحقق لاحقًا"),
    "pending_limit": ("You reached the limit of {n} pending applications", "وصلت إلى الحد الأقصى وهو {n} من الطلبات المعلقة"),
    "not_open": ("This project is no longer open", "لم يعد هذا المشروع مفتوحًا"),
    "hide_ok": ("We will hide this project", "سنخفي هذا المشروع"),
    "note": ("This is a suggestion and not a guarantee of quality", "هذا اقتراح وليس ضمانًا للجودة"),
    # NOT in the story (my additions - the story does not define them):
    "account_not_active": ("Your account is not active", "حسابك غير نشط"),
    "not_team_lead": ("Only the Team Lead can see recommendations for the team", "قائد الفريق فقط يرى المشاريع المقترحة للفريق"),
    "select_team": ("Select a team", "اختر فريقًا"),
    "project_limit_banner": ("You already work on {n} projects, so you cannot start a new one now", "تعمل حاليًا على {n} مشاريع، لذلك لا يمكنك بدء مشروع جديد الآن"),
}


def _m(code, **kw):
    en, ar = MSG[code]
    return en.format(**kw), ar.format(**kw)


# ------------------------------------------------------------------ access / context
def _active_member_ids(team_id, devs, members):
    m = members[(members["team_id"] == team_id) & (members["member_status"] == "Active")]
    active_devs = set(devs.loc[devs["account_status"] == "Active", "developer_id"])
    return [d for d in m["developer_id"] if d in active_devs]


def available_modes(dev_id, devs, teams, members):
    """The switch 'For Me / For My Team' exists only for the Lead of an ACTIVE team."""
    modes = {"me": None, "team": []}
    leads = members[(members["developer_id"] == dev_id) & (members["role"] == "Lead") & (members["member_status"] == "Active")]
    for tid in leads["team_id"]:
        t = teams[teams["team_id"] == tid].iloc[0]
        if t["team_status"] == "Active" and len(_active_member_ids(tid, devs, members)) >= MIN_TEAM_ACTIVE:
            modes["team"].append(tid)
    return modes


def check_access(dev_id, devs, teams, members, mode="me", team_id=None):
    """Returns (error_code or None, candidate_id)."""
    row = devs[devs["developer_id"] == dev_id]
    if row.empty or row.iloc[0]["account_status"] != "Active":
        return "account_not_active", None
    if row.iloc[0]["completion_pct"] < MIN_PROFILE_COMPLETION:
        return "incomplete_profile", None
    if mode == "me":
        return None, dev_id

    leads = members[(members["developer_id"] == dev_id) & (members["role"] == "Lead") & (members["member_status"] == "Active")]["team_id"].tolist()
    if not leads:
        return "not_team_lead", None
    if team_id is None:
        if len(leads) > 1:
            return "select_team", None
        team_id = leads[0]
    if team_id not in leads:
        return "not_team_lead", None
    t = teams[teams["team_id"] == team_id].iloc[0]
    if t["team_status"] != "Active" or len(_active_member_ids(team_id, devs, members)) < MIN_TEAM_ACTIVE:
        return "team_not_active", None
    return None, team_id


# ------------------------------------------------------------------ explanation
def _largest_remainder(points, target):
    """Whole-number shares that add up EXACTLY to the score (story: 'the sum of the shares is the score')."""
    floors = {k: int(np.floor(v)) for k, v in points.items()}
    left = target - sum(floors.values())
    order = sorted(points, key=lambda k: points[k] - floors[k], reverse=True)
    for k in order[:max(left, 0)]:
        floors[k] += 1
    return floors


def explain_score(project, cand, weights=DEFAULT_WEIGHTS):
    """'Why this score?' - uses the DEFAULT platform weights."""
    req = [s for s in project["required_skills"]]
    pref = [s for s in project["preferred_skills"]]
    sk = cand["skills"]
    res = score_one({s.lower() for s in req}, {s.lower() for s in pref}, project["required_years"], cand, weights)
    shares = _largest_remainder(res["points"], res["score"])
    got_req = [s for s in req if s.lower() in sk]
    got_pref = [s for s in pref if s.lower() in sk]
    sentences = {
        "required": f"You cover {len(got_req)} of {len(req)} required skills" + (f": {', '.join(got_req)}" if got_req else ""),
        "preferred": (f"You cover {len(got_pref)} of {len(pref)} preferred skills" if pref else "The project lists no preferred skills"),
        "experience": f"Your experience ({cand['years']:.1f} yrs) vs. about {project['required_years']} yrs asked",
        "availability": "You are available" if cand["avail_factor"] >= 1 else ("You are unavailable" if cand["avail_factor"] == 0 else "Availability is reduced (project limit)"),
        "quality": "Based on verification, portfolio and profile completion",
    }
    return {
        "score": res["score"],
        "shares": shares,
        "sentences": sentences,
        "missing_required": [s for s in req if s.lower() not in sk],
        "skills_used": sorted(sk),
        "note": _m("note"),
    }


# ------------------------------------------------------------------ hide / undo ("Not Interested")
class HiddenStore:
    def __init__(self, clock=time.time):
        self._hidden = {}     # candidate_id (developer OR team) -> set(project_id)
        self._last = {}       # (candidate_id, project_id) -> time hidden
        self.feedback_log = []   # stub for US-70
        self._clock = clock

    def hide(self, candidate_id, project_id):
        self._hidden.setdefault(candidate_id, set()).add(project_id)
        self._last[(candidate_id, project_id)] = self._clock()
        self.feedback_log.append({"candidate_id": candidate_id, "project_id": project_id, "type": "not_interested"})
        return _m("hide_ok")

    def undo(self, candidate_id, project_id):
        t = self._last.get((candidate_id, project_id))
        if t is None or self._clock() - t > UNDO_SECONDS:
            return False
        self._hidden[candidate_id].discard(project_id)
        return True

    def unhide(self, candidate_id, project_id):          # from the recommendation settings (later than 10 s)
        self._hidden.get(candidate_id, set()).discard(project_id)

    def hidden_ids(self, candidate_id):
        return set(self._hidden.get(candidate_id, set()))


# ------------------------------------------------------------------ main function
def _budget_text(p):
    if p.budget_type == "hourly" and pd.notna(p.hourly_low):
        hi = p.hourly_high if pd.notna(p.hourly_high) else p.hourly_low
        return f"${p.hourly_low:g}-${hi:g}/hr"
    if p.budget_type == "fixed" and pd.notna(p.budget):
        return f"${p.budget:,.0f}"
    return "Not specified"


def recommend_projects(dev_id, projects, candidates, devs, teams, members, interactions,
                       hidden=None, mode="me", team_id=None, weights=DEFAULT_WEIGHTS):
    """
    Returns dict: error, items (DataFrame, up to 30, with rank/page), banners, apply rules, updated_at.
    `projects` needs: project_id, title, required_skills, preferred_skills, required_years, owner_user_id,
                      status, accepts, budget_type, budget, hourly_low, hourly_high, published_date, description_body
    """
    err, cid = check_access(dev_id, devs, teams, members, mode, team_id)
    if err:
        en, ar = _m(err)
        return {"error": err, "message_en": en, "message_ar": ar, "items": pd.DataFrame(), "banners": []}

    cand = candidates[candidates["candidate_id"] == cid]
    if cand.empty:                                   # e.g. team without active members
        en, ar = _m("team_not_active")
        return {"error": "team_not_active", "message_en": en, "message_ar": ar, "items": pd.DataFrame(), "banners": []}
    cand = cand.iloc[0]
    ctype = cand["candidate_type"]

    # ---- who can never see "their own" project
    owner_ids = {dev_id} if mode == "me" else set(_active_member_ids(cid, devs, members)) | {dev_id}

    # ---- projects that must not appear
    mine = interactions[interactions["candidate_id"] == cid]
    blocked = set(mine.loc[mine["status"].isin(["Applied", "Invited", "Rejected"]), "project_id"])   # applied / pending invite / rejected
    blocked |= (hidden.hidden_ids(cid) if hidden else set())

    wanted = "individuals" if ctype == "Developer" else "teams"
    pool = projects[(projects["status"] == "Open") & projects["accepts"].isin(["both", wanted])]

    rows = []
    for p in pool.itertuples(index=False):
        if p.project_id in blocked or p.owner_user_id in owner_ids or len(p.required_skills) == 0:
            continue
        req = {s.lower() for s in p.required_skills}
        pref = {s.lower() for s in p.preferred_skills}
        if not (req & cand["skills"]):                       # same design rule as US-66: >= 1 required skill
            continue
        res = score_one(req, pref, p.required_years, cand, weights)
        if res["score"] < MIN_SCORE:
            continue
        rows.append({
            "project_id": p.project_id, "title": p.title, "client": f"Client {p.owner_user_id}",
            "description_short": (p.description_body or "")[:DESC_CHARS],
            "required_skills": list(p.required_skills),
            "score": res["score"],
            "matched_skills": [s for s in p.required_skills if s.lower() in cand["skills"]][:5],
            "missing_skills": [s for s in p.required_skills if s.lower() not in cand["skills"]][:3],
            "budget": _budget_text(p), "published_date": p.published_date,
        })

    items = pd.DataFrame(rows, columns=["project_id", "title", "client", "description_short", "required_skills",
                                        "score", "matched_skills", "missing_skills", "budget", "published_date"])
    if len(items):
        items = (items.sort_values(["score", "published_date", "project_id"], ascending=[False, False, True], na_position="last")
                      .head(MAX_RECOMMENDATIONS).reset_index(drop=True))
    items["rank"] = np.arange(1, len(items) + 1)
    items["page"] = (items["rank"] - 1) // PAGE_SIZE + 1

    # ---- banners + apply rules
    banners = []
    if cand["at_limit"] and ctype == "Developer":
        banners.append(_m("project_limit_banner", n=MAX_ACTIVE_PROJECTS))     # does NOT disable Apply
    pending = int((mine["status"] == "Applied").sum())
    limit = PENDING_LIMIT[ctype]
    can_apply = pending < limit
    apply_reason = None if can_apply else _m("pending_limit", n=limit)
    if not can_apply:
        banners.append(apply_reason)
    items["can_apply"] = can_apply
    items["apply_blocked_reason"] = [apply_reason] * len(items)
    items["apply_form"] = "DEVSYNC-US-40" if ctype == "Developer" else "DEVSYNC-US-41"

    out = {"error": None, "candidate_id": cid, "candidate_type": ctype, "items": items, "banners": banners,
           "total": len(items), "updated_at": pd.Timestamp.now(tz="UTC")}
    if len(items) == 0:
        out["message_en"], out["message_ar"] = _m("no_match")
    return out


def get_page(result, page=1):
    it = result["items"]
    return it[it["page"] == page] if len(it) else it


def still_open(project_id, projects):
    """Called when the user opens a project (AC16) and when the saved list is displayed (AC15)."""
    r = projects[projects["project_id"] == project_id]
    return (not r.empty) and r.iloc[0]["status"] == "Open"
