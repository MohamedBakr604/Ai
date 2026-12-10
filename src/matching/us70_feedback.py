"""
us70_feedback.py  -  DEVSYNC-US-70  Give Feedback on a Match
One feedback store for ALL suggestion screens:
    surface "us66"  client sees a developer/team for his project      scope_id = project_id   item_id = candidate_id
    surface "us68"  developer / team lead sees a project               scope_id = developer_id or team_id   item_id = project_id
    surface "us69"  team lead sees a developer for the missing skills  scope_id = team_id      item_id = developer_id

It REPLACES the temporary HiddenStore of US-68: "Not Interested" == negative feedback with reason "not_interested".
`hidden_ids(scope_id)` has the same signature, so `recommend_projects(..., hidden=feedback_service)` works unchanged.
In v1.0 feedback NEVER changes a score (AC13) - it only hides items and is stored for measuring quality.
"""
import re
import time
from dataclasses import dataclass
from typing import Optional

import pandas as pd

SURFACES = {"us66", "us68", "us69"}
VALUES = {"good", "bad"}
MAX_COMMENT = 300
UNDO_SECONDS = 10
MAX_PER_HOUR = 60
RETENTION_DAYS = 365
EVENTS = {"opened", "invited", "application_started"}      # implicit signals (AC14)
NOT_INTERESTED = "not_interested"

REASONS = {   # code: (EN, AR)
    "skills": ("Skills do not fit", "المهارات غير مناسبة"),
    "experience": ("Experience level does not fit", "مستوى الخبرة غير مناسب"),
    "not_available": ("Not available", "غير متاح"),
    "budget": ("Budget or rate does not fit", "الميزانية أو السعر غير مناسب"),
    NOT_INTERESTED: ("Not interested in this kind of work", "غير مهتم بهذا النوع من العمل"),
    "other": ("Other", "أخرى"),
}

MSG = {   # code: (EN, AR) - copied from the story
    "hide_ok": ("Thanks for your feedback. We will hide this match", "شكرًا لتقييمك، سنخفي هذه المطابقة"),
    "save_failed": ("Your feedback could not be saved. Please try again", "تعذر حفظ تقييمك، يرجى المحاولة مرة أخرى"),
    "too_many": ("You sent too many feedbacks. Try again later", "أرسلت تقييمات كثيرة، حاول لاحقًا"),
    "suspended": ("Your account is suspended and cannot send feedback", "حسابك موقوف ولا يمكنه إرسال تقييمات"),
    "invalid_reason": ("Choose one of the listed reasons", "اختر سببًا من الأسباب المعروضة"),
    "comment_too_long": ("The comment cannot exceed 300 characters", "لا يمكن أن يتجاوز التعليق 300 حرف"),
    "undo_failed": ("The action could not be undone. Please try again", "تعذر التراجع عن الإجراء، يرجى المحاولة مرة أخرى"),
    # NOT in the story (my additions):
    "thanks": ("Thanks for your feedback", "شكرًا لتقييمك"),
    "invalid_request": ("Invalid request", "طلب غير صالح"),
}


@dataclass
class Result:
    ok: bool
    code: str
    message_en: str = ""
    message_ar: str = ""
    hidden: bool = False
    undo_until: Optional[float] = None


def _r(ok, code, **kw):
    en, ar = MSG[code]
    return Result(ok, code, en, ar, **kw)


def clean_comment(text):
    """Spaces only == empty. Scripts, HTML tags and links are removed (story: 'cleaned of scripts and links')."""
    if text is None:
        return None
    t = re.sub(r"<script.*?>.*?</script>", "", str(text), flags=re.I | re.S)
    t = re.sub(r"<[^>]*>", "", t)
    t = re.sub(r"(https?://|www\.)\S+", "", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip()
    return t or None


class FeedbackService:
    """In-memory store. In the real system: table `match_feedback` + `match_events` (see to_dataframe for the columns)."""

    def __init__(self, clock=time.time):
        self._clock = clock
        self._rows = {}          # (giver, surface, scope, item) -> dict
        self._saves = {}         # giver -> [timestamps of saved feedback]  (rate limit)
        self._events = []
        self.fail_next_save = False      # test hook (AC18)

    # ------------------------------------------------------------ write
    def submit(self, giver_id, surface, scope_id, item_id, value, reason=None, comment=None, account_status="Active"):
        if account_status == "Suspended":
            return _r(False, "suspended")
        if surface not in SURFACES or value not in VALUES:
            return _r(False, "invalid_request")

        if value == "bad":
            if reason is not None and (reason not in REASONS or (reason == "budget" and surface == "us69")):
                return _r(False, "invalid_reason")           # budget is not offered to a Team Lead rating a developer
            text = None if comment is None else str(comment).strip()
            if text and len(text) > MAX_COMMENT:
                return _r(False, "comment_too_long")
            comment = clean_comment(comment)
        else:                                                # reason / comment exist only after "Not a Good Match"
            reason, comment = None, None

        now = self._clock()
        recent = [t for t in self._saves.get(giver_id, []) if now - t < 3600]
        if len(recent) >= MAX_PER_HOUR:                      # AC16 (invalid requests above do not count)
            return _r(False, "too_many")

        key = (giver_id, surface, scope_id, item_id)
        try:
            if self.fail_next_save:
                self.fail_next_save = False
                raise IOError("simulated DB failure")
            old = self._rows.get(key)
            self._rows[key] = {"giver_id": giver_id, "surface": surface, "scope_id": scope_id, "item_id": item_id,
                               "value": value, "reason": reason, "comment": comment,
                               "created_at": old["created_at"] if old else now, "updated_at": now}
            self._saves[giver_id] = recent + [now]
        except Exception:
            return _r(False, "save_failed")                   # AC18: item is NOT hidden

        if value == "bad":
            return _r(True, "hide_ok", hidden=True, undo_until=now + UNDO_SECONDS)
        return _r(True, "thanks")

    def not_interested(self, giver_id, scope_id, project_id, account_status="Active"):
        """US-68 'Not Interested' is the same action as a negative feedback (AC11)."""
        return self.submit(giver_id, "us68", scope_id, project_id, "bad", reason=NOT_INTERESTED, account_status=account_status)

    def remove(self, giver_id, surface, scope_id, item_id):
        """Clicking the selected button again, or 'Show Again' in 'Hidden matches' (negative feedback is removed too)."""
        return self._rows.pop((giver_id, surface, scope_id, item_id), None) is not None

    show_again = remove

    def undo(self, giver_id, surface, scope_id, item_id):
        """Only within 10 s of the last save; removes the feedback with it (AC7)."""
        row = self._rows.get((giver_id, surface, scope_id, item_id))
        if row is None or self._clock() - row["updated_at"] > UNDO_SECONDS:
            return _r(False, "undo_failed")
        del self._rows[(giver_id, surface, scope_id, item_id)]
        return Result(True, "undone")

    # ------------------------------------------------------------ read
    def my_feedback(self, giver_id, surface, scope_id, item_id):
        r = self._rows.get((giver_id, surface, scope_id, item_id))
        return None if r is None else dict(r)

    def hidden_ids(self, scope_id, surface=None):
        """Items hidden in this scope. Same name/signature as the old HiddenStore -> drop-in for US-68."""
        return {r["item_id"] for r in self._rows.values()
                if r["value"] == "bad" and r["scope_id"] == scope_id and (surface is None or r["surface"] == surface)}

    def hidden_items(self, giver_id):
        """'Hidden matches' screen."""
        rows = [r for r in self._rows.values() if r["giver_id"] == giver_id and r["value"] == "bad"]
        return pd.DataFrame(rows, columns=["surface", "scope_id", "item_id", "reason", "updated_at"]) if rows else \
            pd.DataFrame(columns=["surface", "scope_id", "item_id", "reason", "updated_at"])

    # ------------------------------------------------------------ implicit signals (AC14) - no message to the user
    def record_event(self, giver_id, surface, scope_id, item_id, event):
        if event in EVENTS and surface in SURFACES:
            self._events.append({"giver_id": giver_id, "surface": surface, "scope_id": scope_id,
                                 "item_id": item_id, "event": event, "at": self._clock()})

    # ------------------------------------------------------------ admin / analysis
    def to_dataframe(self, include_comments=False):
        cols = ["giver_id", "surface", "scope_id", "item_id", "value", "reason", "created_at", "updated_at"]
        df = pd.DataFrame(list(self._rows.values()), columns=cols + ["comment"])
        return df if include_comments else df[cols]

    def events_dataframe(self):
        return pd.DataFrame(self._events, columns=["giver_id", "surface", "scope_id", "item_id", "event", "at"])

    def admin_totals(self):
        """Totals by type and reason only - never comments, never who gave them (AC12)."""
        df = self.to_dataframe()
        if df.empty:
            return pd.DataFrame(columns=["surface", "value", "reason", "count"])
        return (df.assign(reason=df["reason"].fillna("(none)")).groupby(["surface", "value", "reason"]).size()
                  .reset_index(name="count"))

    def positive_share(self, surface=None):
        """The quality number the story wants to measure: share of 'Good Match'."""
        df = self.to_dataframe()
        if surface:
            df = df[df["surface"] == surface]
        return None if df.empty else float((df["value"] == "good").mean())

    # ------------------------------------------------------------ retention (AC17)
    def purge_old_comments(self):
        limit = self._clock() - RETENTION_DAYS * 86400
        n = 0
        for r in self._rows.values():
            if r["comment"] and r["updated_at"] < limit:
                r["comment"] = None
                n += 1
        return n

    def delete_user_data(self, user_id):
        """Account deleted: the comments go; anonymous rows stay for the totals."""
        n = 0
        for r in self._rows.values():
            if r["giver_id"] == user_id:
                n += r["comment"] is not None
                r["comment"] = None
        return n
