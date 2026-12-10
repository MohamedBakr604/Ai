"""Scoring and candidate loading shared by US-66 / US-68 / US-69.

FAIRNESS (US-69 AC15): the score is computed ONLY from skills, years of
experience, availability and profile quality. Name, photo, gender, age,
nationality and country are never read by this module.
"""
import math

WEIGHTS = {"coverage": 60, "availability": 20, "experience": 10, "profile": 10}
EXPERIENCE_CAP_YEARS = 10
AT_LIMIT_PROJECTS = 3
AT_LIMIT_AVAILABILITY_FACTOR = 0.5  # developer at the 3-project limit scores lower, not removed


def score_candidate(coverage_ratio, availability, active_projects, years, quality):
    """Return an int 0..100. Same input always gives the same output."""
    if availability == "Unavailable":
        avail = 0.0
    elif active_projects >= AT_LIMIT_PROJECTS:
        avail = AT_LIMIT_AVAILABILITY_FACTOR
    else:
        avail = 1.0
    exp = min(max(years, 0), EXPERIENCE_CAP_YEARS) / EXPERIENCE_CAP_YEARS
    prof = min(max(quality, 0), 100) / 100.0
    cov = min(max(coverage_ratio, 0.0), 1.0)
    total = (WEIGHTS["coverage"] * cov + WEIGHTS["availability"] * avail
             + WEIGHTS["experience"] * exp + WEIGHTS["profile"] * prof)
    return int(math.floor(total + 0.5))


def skill_names(conn):
    return {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM skills")}


def user_skill_sets(conn):
    out = {}
    for r in conn.execute("SELECT user_id, skill_id FROM user_skills"):
        out.setdefault(r["user_id"], set()).add(r["skill_id"])
    return out


def project_skill_ids(conn, project_id):
    return [r["skill_id"] for r in conn.execute(
        "SELECT skill_id FROM project_skills WHERE project_id=? ORDER BY skill_id", (project_id,))]


def active_member_ids(conn, team_id):
    return [r["user_id"] for r in conn.execute(
        "SELECT user_id FROM team_members WHERE team_id=? AND status='active'", (team_id,))]


def team_skill_union(conn, team_id):
    """{skill_id: [member user ids]} for ACTIVE members only (US-69 AC8)."""
    sets = user_skill_sets(conn)
    out = {}
    for uid in active_member_ids(conn, team_id):
        for sid in sets.get(uid, ()):
            out.setdefault(sid, []).append(uid)
    return out


def eligible_developers(conn):
    """Developers allowed to appear in any recommendation list:
    Active account, complete profile, 'Appear in recommendations' ON."""
    sets = user_skill_sets(conn)
    rows = conn.execute("""
        SELECT u.id, u.name, u.photo, p.headline, p.years_experience, p.availability,
               p.active_projects, p.profile_quality, p.verified, p.updated_at
        FROM users u JOIN dev_profiles p ON p.user_id = u.id
        WHERE u.role='developer' AND u.status='Active'
          AND p.profile_complete=1 AND p.appear_in_recommendations=1
    """).fetchall()
    devs = []
    for r in rows:
        d = dict(r)
        d["skills"] = sets.get(r["id"], set())
        devs.append(d)
    return devs


def marks(dev):
    return {
        "verified": bool(dev["verified"]),
        "unavailable": dev["availability"] == "Unavailable",
        "at_limit": dev["active_projects"] >= AT_LIMIT_PROJECTS,
    }


def rank_key(item):
    # highest score first; equal scores -> most recent profile update; then id (stable)
    return (-item["score"], -item["_updated_at"], item["id"])


def developer_item(dev, covered_ids, total_needed, names):
    ratio = len(covered_ids) / total_needed if total_needed else 0.0
    return {
        "kind": "developer",
        "id": dev["id"],
        "name": dev["name"],
        "photo": dev["photo"],
        "headline": dev["headline"],
        "covered_skills": [names[s] for s in sorted(covered_ids)],
        "score": score_candidate(ratio, dev["availability"], dev["active_projects"],
                                 dev["years_experience"], dev["profile_quality"]),
        "availability": dev["availability"],
        "years_experience": dev["years_experience"],
        "marks": marks(dev),
        "_updated_at": dev["updated_at"],
    }


def strip_private(items):
    for it in items:
        it.pop("_updated_at", None)
    return items
