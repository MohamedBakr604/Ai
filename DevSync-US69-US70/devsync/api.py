"""HTTP-agnostic request handler: handle(...) -> (status, json). server.py wraps it in http.server,
tests call it directly.

AUTH: demo stand-in. The caller identifies itself with the `X-User-Id` header. Replace with the real
session/JWT mechanism of the platform before production.
"""
import json
import re
import sys
import traceback

from . import db
from . import feedback as fb
from . import matching as m
from . import teams as tm
from .errors import ApiError

ROUTES = []


def route(method, pattern, public=False):
    rx = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>\\d+)", pattern) + "$")

    def deco(fn):
        ROUTES.append((method, rx, fn, public))
        return fn
    return deco


class Ctx:
    def __init__(self, conn, user, params, query, body):
        self.conn, self.user, self.params, self.query, self.body = conn, user, params, query, body

    def pid(self, name):
        return int(self.params[name])


# ------------------------------------------------------------------ meta / demo session

@route("GET", "/api/users", public=True)
def users(c):
    return 200, [dict(r) for r in c.conn.execute(
        "SELECT id, name, role, status FROM users WHERE status!='Deleted' ORDER BY "
        "CASE role WHEN 'client' THEN 0 WHEN 'developer' THEN 1 ELSE 2 END, id")]


@route("GET", "/api/me")
def me(c):
    u = c.user
    led = c.conn.execute("SELECT id FROM teams WHERE lead_id=? AND disbanded=0 ORDER BY id", (u["id"],)).fetchone()
    teams = [r["team_id"] for r in c.conn.execute(
        "SELECT team_id FROM team_members WHERE user_id=? AND status='active'", (u["id"],))]
    return 200, {"id": u["id"], "name": u["name"], "role": u["role"], "status": u["status"],
                 "led_team_id": led["id"] if led else None, "team_ids": teams}


@route("DELETE", "/api/me")
def delete_me(c):
    fb.delete_user_comments(c.conn, c.user["id"])  # comments go with the account (AC17)
    c.conn.execute("UPDATE users SET status='Deleted' WHERE id=?", (c.user["id"],))
    return 200, {"ok": True}


@route("GET", "/api/skills")
def skills(c):
    return 200, [{"id": k, "name": v} for k, v in m.skill_names(c.conn).items()]


@route("GET", "/api/me/invitations")
def my_invitations(c):
    return 200, tm.my_invitations(c.conn, c.user)


@route("GET", "/api/developers/{id}")
def developer_profile(c):  # US-16 stand-in (public profile)
    d = next((x for x in m.eligible_developers(c.conn) if x["id"] == c.pid("id")), None)
    if not d:
        raise ApiError(404, "not_found")
    names = m.skill_names(c.conn)
    return 200, {"id": d["id"], "name": d["name"], "headline": d["headline"], "photo": d["photo"],
                 "years_experience": d["years_experience"], "availability": d["availability"],
                 "skills": [names[s] for s in sorted(d["skills"])], "marks": m.marks(d)}


# ------------------------------------------------------------------ US-69

@route("GET", "/api/teams/{id}")
def team(c):
    return 200, tm.team_page(c.conn, c.user, c.pid("id"))


@route("GET", "/api/teams/{id}/projects")
def team_projects(c):
    tm.require_lead(c.conn, c.user, c.pid("id"))
    return 200, tm.open_projects_for_team(c.conn, c.pid("id"))


@route("POST", "/api/teams/{id}/analysis")
def analysis(c):
    body = c.body if isinstance(c.body, dict) else {}
    return 200, tm.analyze(c.conn, c.user, c.pid("id"), body.get("target"), body.get("page", 1))


@route("POST", "/api/teams/{id}/invitations")
def invitations(c):
    body = c.body if isinstance(c.body, dict) else {}
    dev_id = body.get("developer_id")
    if not isinstance(dev_id, int) or isinstance(dev_id, bool):
        raise ApiError(400, "invalid_request")
    return 201, tm.invite(c.conn, c.user, c.pid("id"), dev_id, body.get("source"))


# ------------------------------------------------------------------ US-66 / US-68 stand-ins

@route("GET", "/api/client/projects")
def client_projects(c):
    if c.user["role"] != "client":
        raise ApiError(403, "forbidden")
    return 200, tm.client_projects(c.conn, c.user)


@route("GET", "/api/projects/{id}/suggestions")
def project_suggestions(c):
    return 200, tm.client_suggestions(c.conn, c.user, c.pid("id"))


@route("GET", "/api/recommendations/projects")
def recommendations(c):
    team_id = c.query.get("team_id")
    if team_id is not None:
        if not str(team_id).isdigit():
            raise ApiError(400, "invalid_request")
        team_id = int(team_id)
    return 200, tm.project_recommendations(c.conn, c.user, team_id)


# ------------------------------------------------------------------ US-70

@route("PUT", "/api/feedback")
def put_feedback(c):
    return 200, fb.submit(c.conn, c.user, c.body)


@route("DELETE", "/api/feedback/{id}")
def delete_feedback(c):
    return 200, fb.remove(c.conn, c.user, c.pid("id"))


@route("POST", "/api/feedback/{id}/undo")
def undo_feedback(c):
    return 200, fb.undo(c.conn, c.user, c.pid("id"))


@route("GET", "/api/feedback/hidden")
def hidden(c):
    return 200, fb.list_hidden(c.conn, c.user)


EVENT_TYPES = ("opened", "application_started", "invitation_sent")


@route("POST", "/api/events")
def events(c):
    b = c.body if isinstance(c.body, dict) else {}
    if b.get("type") not in EVENT_TYPES:
        raise ApiError(400, "invalid_request")
    fb.record_event(c.conn, c.user["id"], b["type"], b.get("item_type"), b.get("item_id"),
                    b.get("context_type"), b.get("context_id"))
    return 204, None  # silent: no message is shown to the user (AC14)


@route("GET", "/api/admin/feedback-totals")
def totals(c):
    if c.user["role"] != "admin":
        raise ApiError(403, "forbidden")
    return 200, fb.admin_totals(c.conn)


# ------------------------------------------------------------------ dispatcher

def _fallback_error(path):
    if path.endswith("/analysis"):
        return "analysis_failed"
    if path.endswith("/undo"):
        return "undo_failed"
    if path.startswith("/api/feedback"):
        return "save_failed"
    return "server_error"


def handle(db_path, method, path, query=None, headers=None, body=None):
    query = query or {}
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    conn = db.connect(db_path)
    try:
        for r_method, rx, fn, public in ROUTES:
            mt = rx.match(path)
            if r_method == method and mt:
                break
        else:
            raise ApiError(404, "not_found")

        user = None
        if not public:
            uid = headers.get("x-user-id", "")
            if not uid.isdigit():
                raise ApiError(401, "unauthorized")
            user = conn.execute("SELECT * FROM users WHERE id=? AND status!='Deleted'", (int(uid),)).fetchone()
            if not user:
                raise ApiError(401, "unauthorized")

        data = None
        if body:
            try:
                data = json.loads(body) if isinstance(body, (bytes, str)) else body
            except ValueError:
                raise ApiError(400, "invalid_request")
        status, obj = fn(Ctx(conn, user, mt.groupdict(), query, data))
        conn.commit()
        return status, obj
    except ApiError as e:
        conn.rollback()
        return e.status, e.payload()
    except Exception:
        conn.rollback()
        traceback.print_exc(file=sys.stderr)
        return 500, ApiError(500, _fallback_error(path)).payload()
    finally:
        conn.close()
