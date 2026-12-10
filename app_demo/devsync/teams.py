"""DEVSYNC-US-69: Recommend Missing Team Member
(+ small stand-ins for US-19 invitations, US-66 and US-68 so the feedback of US-70 has real lists to act on)."""
import math

from . import feedback as fb
from . import matching as m
from .clock import clock
from .errors import ApiError

MAX_TEAM_MEMBERS = 10
MAX_TARGET_SKILLS = 5
MAX_CANDIDATES = 20
PAGE_SIZE = 10


# --------------------------------------------------------------------------- team guards

def _team_row(conn, team_id):
    t = conn.execute("SELECT * FROM teams WHERE id=?", (team_id,)).fetchone()
    if not t:
        raise ApiError(404, "not_found")
    return t


def require_lead(conn, user, team_id):
    """Team exists -> user is the Team Lead -> team not disbanded."""
    team = _team_row(conn, team_id)
    if team["lead_id"] != user["id"]:
        raise ApiError(403, "not_team_lead")
    if team["disbanded"]:
        raise ApiError(409, "team_disbanded")
    return team


def member_count(conn, team_id):
    return len(m.active_member_ids(conn, team_id))


def require_not_full(conn, team_id):
    if member_count(conn, team_id) >= MAX_TEAM_MEMBERS:
        raise ApiError(409, "team_full")


def team_page(conn, user, team_id):
    team = _team_row(conn, team_id)
    members = m.active_member_ids(conn, team_id)
    if user["id"] not in members:
        raise ApiError(403, "forbidden")
    names = m.skill_names(conn)
    sets = m.user_skill_sets(conn)
    people = []
    for uid in members:
        u = conn.execute("SELECT id, name, photo FROM users WHERE id=?", (uid,)).fetchone()
        people.append({"id": u["id"], "name": u["name"], "photo": u["photo"],
                       "is_lead": uid == team["lead_id"],
                       "skills": [names[s] for s in sorted(sets.get(uid, ()))]})
    is_lead = team["lead_id"] == user["id"]
    full = len(members) >= MAX_TEAM_MEMBERS
    return {"id": team["id"], "name": team["name"], "disbanded": bool(team["disbanded"]),
            "is_lead": is_lead, "member_count": len(members), "max_members": MAX_TEAM_MEMBERS,
            "active": len(members) >= 2, "members": people,
            # button is shown to the Team Lead of a non-disbanded team only; disabled when full
            "show_find_missing": is_lead and not team["disbanded"],
            "find_missing_disabled": full}


def open_projects_for_team(conn, team_id):
    """Open projects that accept teams and that the team has not applied to / was not rejected for."""
    names = m.skill_names(conn)
    rows = conn.execute("""
        SELECT p.id, p.title FROM projects p
        WHERE p.status='Open' AND p.accepts_teams=1
          AND NOT EXISTS (SELECT 1 FROM team_applications a WHERE a.team_id=? AND a.project_id=p.id)
        ORDER BY p.title""", (team_id,)).fetchall()
    return [{"id": r["id"], "title": r["title"],
             "skills": [names[s] for s in m.project_skill_ids(conn, r["id"])]} for r in rows]


# --------------------------------------------------------------------------- target

def resolve_target(conn, team_id, target):
    if not isinstance(target, dict):
        raise ApiError(400, "choose_target")
    ttype = target.get("type")
    names = m.skill_names(conn)
    if ttype == "project":
        pid = target.get("project_id")
        if not isinstance(pid, int) or isinstance(pid, bool):
            raise ApiError(400, "choose_target")
        p = conn.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
        if not p or p["status"] != "Open" or not p["accepts_teams"]:
            raise ApiError(409, "project_not_open")
        if conn.execute("SELECT 1 FROM team_applications WHERE team_id=? AND project_id=?",
                        (team_id, pid)).fetchone():
            raise ApiError(409, "project_not_open")
        ids = m.project_skill_ids(conn, pid)
        return {"type": "project", "project_id": pid, "title": p["title"]}, ids
    if ttype == "skills":
        raw = target.get("skill_ids")
        if not isinstance(raw, list) or not raw:
            raise ApiError(400, "choose_target")
        if any(not isinstance(s, int) or isinstance(s, bool) for s in raw):
            raise ApiError(400, "invalid_request")
        ids = list(dict.fromkeys(raw))  # de-duplicate, keep order
        if len(ids) > MAX_TARGET_SKILLS:
            raise ApiError(400, "too_many_skills")
        if any(s not in names for s in ids):
            raise ApiError(400, "invalid_request")
        return {"type": "skills", "skill_ids": ids}, ids
    raise ApiError(400, "choose_target")


# --------------------------------------------------------------------------- analysis (US-69)

def analyze(conn, user, team_id, target, page=1):
    """Calculated at the moment of the click; nothing is stored (AC5)."""
    require_lead(conn, user, team_id)
    require_not_full(conn, team_id)
    target_info, needed = resolve_target(conn, team_id, target)
    names = m.skill_names(conn)

    union = m.team_skill_union(conn, team_id)  # active members only (AC8)
    covered_ids = [s for s in needed if s in union]
    missing_ids = [s for s in needed if s not in union]
    member_names = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM users")}

    result = {
        "target": target_info,
        "summary": {"covered": len(covered_ids), "total": len(needed)},
        "covered": [{"skill_id": s, "skill": names[s],
                     "members": [{"id": u, "name": member_names[u]} for u in union[s]]} for s in covered_ids],
        "missing": [{"skill_id": s, "skill": names[s]} for s in missing_ids],
        "all_covered": not missing_ids,
        "candidates": [], "total_candidates": 0, "page": 1, "page_size": PAGE_SIZE, "total_pages": 0,
    }
    if not missing_ids:
        return result

    excluded = set(m.active_member_ids(conn, team_id)) | {user["id"]}
    excluded |= {r["developer_id"] for r in conn.execute(
        "SELECT developer_id FROM invitations WHERE team_id=? AND status='pending'", (team_id,))}
    fmap = fb.feedback_map(conn, user["id"], "developer", "team", team_id)
    excluded |= fb.hidden_ids(fmap)  # negative feedback hides the developer for this team only

    missing_set = set(missing_ids)
    items = []
    for dev in m.eligible_developers(conn):
        if dev["id"] in excluded:
            continue
        cov = dev["skills"] & missing_set
        if not cov:
            continue
        item = m.developer_item(dev, cov, len(missing_set), names)
        item["my_feedback"] = fmap.get(dev["id"])
        items.append(item)
    items.sort(key=m.rank_key)
    items = m.strip_private(items[:MAX_CANDIDATES])

    try:
        page = max(1, int(page))
    except (TypeError, ValueError):
        page = 1
    result["total_candidates"] = len(items)
    result["total_pages"] = math.ceil(len(items) / PAGE_SIZE)
    result["page"] = page
    result["candidates"] = items[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
    return result


# --------------------------------------------------------------------------- invitation (US-19 stand-in)

def invite(conn, user, team_id, developer_id, source=None):
    require_lead(conn, user, team_id)
    require_not_full(conn, team_id)
    dev = conn.execute("SELECT id, status FROM users WHERE id=? AND role='developer'", (developer_id,)).fetchone()
    if not dev or dev["status"] != "Active" or developer_id in m.active_member_ids(conn, team_id):
        raise ApiError(409, "cannot_invite")
    if conn.execute("SELECT 1 FROM invitations WHERE team_id=? AND developer_id=? AND status='pending'",
                    (team_id, developer_id)).fetchone():
        raise ApiError(409, "already_invited")
    cur = conn.execute("INSERT INTO invitations(team_id, developer_id, status, created_at) VALUES(?,?,?,?)",
                       (team_id, developer_id, "pending", clock.now()))
    # The invitation itself carries NO trace of the suggestion (AC14). The source is only an internal
    # measurement signal (US-70 implicit signals) and is never exposed to the invited developer.
    if source == "missing_member":
        fb.record_event(conn, user["id"], "invitation_sent", "developer", developer_id, "team", team_id)
    return {"id": cur.lastrowid, "team_id": team_id, "developer_id": developer_id, "status": "pending"}


def my_invitations(conn, user):
    return [{"id": r["id"], "team_id": r["team_id"], "team_name": r["name"], "status": r["status"]}
            for r in conn.execute(
                "SELECT i.id, i.team_id, t.name, i.status FROM invitations i JOIN teams t ON t.id=i.team_id "
                "WHERE i.developer_id=? ORDER BY i.id", (user["id"],))]


# --------------------------------------------------------------------------- US-66 stand-in (client list)

def client_suggestions(conn, user, project_id):
    p = conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if not p:
        raise ApiError(404, "not_found")
    if p["client_id"] != user["id"]:
        raise ApiError(403, "forbidden")
    names = m.skill_names(conn)
    needed = set(m.project_skill_ids(conn, project_id))
    dmap = fb.feedback_map(conn, user["id"], "developer", "project", project_id)
    tmap = fb.feedback_map(conn, user["id"], "team", "project", project_id)
    dhide, thide = fb.hidden_ids(dmap), fb.hidden_ids(tmap)
    items = []
    for dev in m.eligible_developers(conn):
        cov = dev["skills"] & needed
        if dev["id"] in dhide or not cov:
            continue
        it = m.developer_item(dev, cov, len(needed), names)
        it["my_feedback"] = dmap.get(dev["id"])
        items.append(it)
    if p["accepts_teams"]:
        for t in conn.execute("SELECT * FROM teams WHERE disbanded=0 AND appear_in_recommendations=1"):
            if t["id"] in thide:
                continue
            union = m.team_skill_union(conn, t["id"])
            cov = set(union) & needed
            if not cov:
                continue
            items.append({"kind": "team", "id": t["id"], "name": t["name"],
                          "member_count": member_count(conn, t["id"]),
                          "covered_skills": [names[s] for s in sorted(cov)],
                          "score": int(math.floor(100 * len(cov) / len(needed) + 0.5)),
                          "my_feedback": tmap.get(t["id"]), "_updated_at": 0})
    items.sort(key=m.rank_key)
    return {"project": {"id": p["id"], "title": p["title"]},
            "items": m.strip_private(items[:MAX_CANDIDATES])}


def client_projects(conn, user):
    return [{"id": r["id"], "title": r["title"], "status": r["status"]}
            for r in conn.execute("SELECT id, title, status FROM projects WHERE client_id=? ORDER BY id",
                                  (user["id"],))]


# --------------------------------------------------------------------------- US-68 stand-in (project recommendations)

def project_recommendations(conn, user, team_id=None):
    names = m.skill_names(conn)
    if team_id is not None:
        require_lead(conn, user, team_id)
        have = set(m.team_skill_union(conn, team_id))
        ctx_type, ctx_id = "team", team_id
        rows = conn.execute("""
            SELECT p.*, u.name AS client_name FROM projects p JOIN users u ON u.id=p.client_id
            WHERE p.status='Open' AND p.accepts_teams=1
              AND NOT EXISTS (SELECT 1 FROM team_applications a WHERE a.team_id=? AND a.project_id=p.id)
        """, (team_id,)).fetchall()
    else:
        if user["role"] != "developer":
            raise ApiError(403, "forbidden")
        have = m.user_skill_sets(conn).get(user["id"], set())
        ctx_type, ctx_id = "self", 0
        rows = conn.execute("""
            SELECT p.*, u.name AS client_name FROM projects p JOIN users u ON u.id=p.client_id
            WHERE p.status='Open' AND p.accepts_individuals=1""").fetchall()
    fmap = fb.feedback_map(conn, user["id"], "project", ctx_type, ctx_id)
    hidden = fb.hidden_ids(fmap)
    items = []
    for p in rows:
        if p["id"] in hidden:
            continue
        need = m.project_skill_ids(conn, p["id"])
        if not need:
            continue
        overlap = [s for s in need if s in have]
        if not overlap:
            continue
        items.append({"kind": "project", "id": p["id"], "title": p["title"], "client_name": p["client_name"],
                      "skills": [{"name": names[s], "matched": s in have} for s in need],
                      "score": int(math.floor(100 * len(overlap) / len(need) + 0.5)),
                      "my_feedback": fmap.get(p["id"]), "_updated_at": 0})
    items.sort(key=m.rank_key)
    return {"context": {"type": ctx_type, "id": ctx_id}, "items": m.strip_private(items)}
