"""DEVSYNC-US-70: Give Feedback on a Match."""
import re

from .clock import clock
from .errors import ApiError

REASONS = ("skills", "experience", "not_available", "budget", "not_interested", "other")
ITEM_TYPES = ("developer", "team", "project")
CONTEXT_TYPES = ("project", "team", "self")
MAX_COMMENT = 300
RATE_LIMIT = 60
RATE_WINDOW = 3600
UNDO_WINDOW = 10
RETENTION = 365 * 86400  # 12 months


def allowed_reasons(item_type, context_type):
    """'Budget or rate' has no meaning for a Team Lead rating a developer
    (the Team Lead does not pay him), so it is not offered there."""
    reasons = list(REASONS)
    if item_type == "developer" and context_type == "team":
        reasons.remove("budget")
    return reasons


def sanitize_comment(text):
    """Remove scripts, HTML tags and links (US-70 field 3)."""
    text = re.sub(r"<script\b.*?</script\s*>", "", text, flags=re.I | re.S)
    text = re.sub(r"<script\b.*", "", text, flags=re.I | re.S)  # unclosed script
    text = re.sub(r"<[^>]*>", "", text)
    text = re.sub(r"(?:https?://|ftp://|www\.)\S+", "", text, flags=re.I)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def _int(v):
    if isinstance(v, bool) or not isinstance(v, int):
        raise ApiError(400, "invalid_request")
    return v


def parse_payload(data):
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_request")
    item_type = data.get("item_type")
    context_type = data.get("context_type")
    value = data.get("value")
    if item_type not in ITEM_TYPES or context_type not in CONTEXT_TYPES or value not in ("good", "bad"):
        raise ApiError(400, "invalid_request")
    item_id = _int(data.get("item_id"))
    context_id = 0 if context_type == "self" else _int(data.get("context_id"))
    return item_type, item_id, context_type, context_id, value


def check_context(conn, user, item_type, item_id, context_type, context_id):
    """Feedback is available only to the user who sees the item (US-70 field 1)."""
    if item_type == "developer":
        if context_type == "project":
            _require_owned_project(conn, user, context_id)
        elif context_type == "team":
            _require_led_team(conn, user, context_id)
        else:
            raise ApiError(400, "invalid_request")
        ok = conn.execute("SELECT 1 FROM users WHERE id=? AND role='developer'", (item_id,)).fetchone()
    elif item_type == "team":
        if context_type != "project":
            raise ApiError(400, "invalid_request")
        _require_owned_project(conn, user, context_id)
        ok = conn.execute("SELECT 1 FROM teams WHERE id=?", (item_id,)).fetchone()
    else:  # project
        if context_type == "team":
            _require_led_team(conn, user, context_id)
        elif context_type == "self":
            if user["role"] != "developer":
                raise ApiError(403, "forbidden")
        else:
            raise ApiError(400, "invalid_request")
        ok = conn.execute("SELECT 1 FROM projects WHERE id=?", (item_id,)).fetchone()
    # NOTE: the item may be closed / no longer visible; feedback is still saved (AC15).
    if not ok:
        raise ApiError(404, "not_found")


def _require_owned_project(conn, user, project_id):
    p = conn.execute("SELECT client_id FROM projects WHERE id=?", (project_id,)).fetchone()
    if not p:
        raise ApiError(404, "not_found")
    if p["client_id"] != user["id"]:
        raise ApiError(403, "forbidden")


def _require_led_team(conn, user, team_id):
    t = conn.execute("SELECT lead_id FROM teams WHERE id=?", (team_id,)).fetchone()
    if not t:
        raise ApiError(404, "not_found")
    if t["lead_id"] != user["id"]:
        raise ApiError(403, "forbidden")


def _check_rate(conn, user_id):
    now = clock.now()
    conn.execute("DELETE FROM feedback_log WHERE ts < ?", (now - RATE_WINDOW,))
    n = conn.execute("SELECT COUNT(*) c FROM feedback_log WHERE user_id=? AND ts >= ?",
                     (user_id, now - RATE_WINDOW)).fetchone()["c"]
    if n >= RATE_LIMIT:
        raise ApiError(429, "too_many_feedbacks")


def submit(conn, user, data):
    if user["status"] == "Suspended":
        raise ApiError(403, "account_suspended")
    item_type, item_id, context_type, context_id, value = parse_payload(data)
    check_context(conn, user, item_type, item_id, context_type, context_id)

    reason = comment = None
    if value == "bad":
        reason = data.get("reason")
        if reason in ("", None):
            reason = None
        elif reason not in allowed_reasons(item_type, context_type):
            raise ApiError(400, "invalid_reason")
        raw = data.get("comment")
        if raw is not None:
            if not isinstance(raw, str):
                raise ApiError(400, "invalid_request")
            if len(raw.strip()) > MAX_COMMENT:
                raise ApiError(400, "comment_too_long")
            comment = sanitize_comment(raw) or None  # spaces only == empty
    _check_rate(conn, user["id"])
    purge_expired_comments(conn)

    now = clock.now()
    row = conn.execute(
        "SELECT id FROM feedback WHERE user_id=? AND item_type=? AND item_id=? "
        "AND context_type=? AND context_id=?",
        (user["id"], item_type, item_id, context_type, context_id)).fetchone()
    if row:  # last feedback replaces the old one
        conn.execute("UPDATE feedback SET value=?, reason=?, comment=?, updated_at=? WHERE id=?",
                     (value, reason, comment, now, row["id"]))
        fid = row["id"]
    else:
        cur = conn.execute(
            "INSERT INTO feedback(user_id,item_type,item_id,context_type,context_id,value,reason,comment,created_at,updated_at)"
            " VALUES(?,?,?,?,?,?,?,?,?,?)",
            (user["id"], item_type, item_id, context_type, context_id, value, reason, comment, now, now))
        fid = cur.lastrowid
    conn.execute("INSERT INTO feedback_log(user_id, ts) VALUES(?,?)", (user["id"], now))
    return {"id": fid, "value": value, "reason": reason, "hidden": value == "bad",
            "undo_seconds": UNDO_WINDOW if value == "bad" else 0}


def _own_row(conn, user, fid):
    row = conn.execute("SELECT * FROM feedback WHERE id=? AND user_id=?", (fid, user["id"])).fetchone()
    if not row:
        raise ApiError(404, "not_found")
    return row


def remove(conn, user, fid):
    """Clicking the selected button again / 'Show Again' in Hidden matches."""
    _own_row(conn, user, fid)
    conn.execute("DELETE FROM feedback WHERE id=?", (fid,))
    return {"ok": True}


def undo(conn, user, fid):
    """Undo is available for 10 seconds and removes the feedback with it."""
    row = conn.execute("SELECT * FROM feedback WHERE id=? AND user_id=?", (fid, user["id"])).fetchone()
    if not row or clock.now() - row["updated_at"] > UNDO_WINDOW:
        raise ApiError(409, "undo_failed")
    conn.execute("DELETE FROM feedback WHERE id=?", (fid,))
    return {"ok": True}


# ---- helpers used by suggestion lists -------------------------------------------------

def feedback_map(conn, user_id, item_type, context_type, context_id):
    """{item_id: {'id':..,'value':..}} for this user in this context."""
    rows = conn.execute(
        "SELECT id, item_id, value FROM feedback WHERE user_id=? AND item_type=? "
        "AND context_type=? AND context_id=?", (user_id, item_type, context_type, context_id))
    return {r["item_id"]: {"id": r["id"], "value": r["value"]} for r in rows}


def hidden_ids(fmap):
    return {iid for iid, f in fmap.items() if f["value"] == "bad"}


def list_hidden(conn, user):
    """Negative feedback of this user, with display names, for the 'Hidden matches' settings."""
    purge_expired_comments(conn)
    out = []
    for r in conn.execute("SELECT * FROM feedback WHERE user_id=? AND value='bad' ORDER BY updated_at DESC",
                          (user["id"],)):
        if r["item_type"] == "developer":
            q = conn.execute("SELECT name FROM users WHERE id=?", (r["item_id"],)).fetchone()
        elif r["item_type"] == "team":
            q = conn.execute("SELECT name FROM teams WHERE id=?", (r["item_id"],)).fetchone()
        else:
            q = conn.execute("SELECT title AS name FROM projects WHERE id=?", (r["item_id"],)).fetchone()
        ctx_name = None
        if r["context_type"] == "project":
            c = conn.execute("SELECT title AS name FROM projects WHERE id=?", (r["context_id"],)).fetchone()
            ctx_name = c["name"] if c else None
        elif r["context_type"] == "team":
            c = conn.execute("SELECT name FROM teams WHERE id=?", (r["context_id"],)).fetchone()
            ctx_name = c["name"] if c else None
        out.append({"id": r["id"], "item_type": r["item_type"], "item_id": r["item_id"],
                    "item_name": q["name"] if q else "?", "context_type": r["context_type"],
                    "context_name": ctx_name, "reason": r["reason"], "comment": r["comment"]})
    return out


# ---- privacy / retention ---------------------------------------------------------------

def purge_expired_comments(conn):
    """Comments older than 12 months are deleted (AC17)."""
    conn.execute("UPDATE feedback SET comment=NULL WHERE comment IS NOT NULL AND updated_at < ?",
                 (clock.now() - RETENTION,))


def delete_user_comments(conn, user_id):
    """Comments are deleted together with the account of the user who wrote them (AC17)."""
    conn.execute("UPDATE feedback SET comment=NULL WHERE user_id=?", (user_id,))


def admin_totals(conn):
    """Admin sees totals by type and reason only - never comments, never who wrote them (AC12)."""
    by_value = {"good": 0, "bad": 0}
    for r in conn.execute("SELECT value, COUNT(*) c FROM feedback GROUP BY value"):
        by_value[r["value"]] = r["c"]
    by_reason = {k: 0 for k in REASONS}
    by_reason["none"] = 0
    for r in conn.execute("SELECT reason, COUNT(*) c FROM feedback WHERE value='bad' GROUP BY reason"):
        by_reason[r["reason"] or "none"] = r["c"]
    by_item = {}
    for r in conn.execute("SELECT item_type, value, COUNT(*) c FROM feedback GROUP BY item_type, value"):
        by_item.setdefault(r["item_type"], {"good": 0, "bad": 0})[r["value"]] = r["c"]
    return {"by_value": by_value, "by_reason": by_reason, "by_item_type": by_item}


def record_event(conn, user_id, etype, item_type=None, item_id=None, context_type=None, context_id=None):
    """Implicit signals (AC14): recorded silently, only for measuring suggestion quality."""
    conn.execute("INSERT INTO events(user_id,type,item_type,item_id,context_type,context_id,ts) VALUES(?,?,?,?,?,?,?)",
                 (user_id, etype, item_type, item_id, context_type, context_id, clock.now()))
