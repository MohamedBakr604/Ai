"""DEVSYNC-US-70 - one test per acceptance criterion (AC1..AC18) plus extras."""
import unittest

from helpers import *  # noqa: F401,F403
from devsync.clock import clock


class US70(ApiTestCase):
    # ---- convenience
    def give(self, user, item_type, item_id, ctx_type, ctx_id, value, **kw):
        body = {"item_type": item_type, "item_id": item_id, "context_type": ctx_type, "context_id": ctx_id, "value": value}
        body.update(kw)
        return self.call(user, "PUT", "/api/feedback", body)

    def client_dev(self, value, dev=NOUR, project=1, **kw):  # client rating a developer for a project
        return self.give(CLIENT_NILE, "developer", dev, "project", project, value, **kw)

    def suggestions(self, project=1, user=CLIENT_NILE):
        return self.call(user, "GET", "/api/projects/%d/suggestions" % project)[1]["items"]

    def lead_candidates(self):
        st, r = self.call(OMAR_LEAD, "POST", "/api/teams/1/analysis", {"target": {"type": "project", "project_id": 1}})
        return {c["id"]: c for c in r["candidates"]}

    # AC1
    def test_ac1_positive_feedback(self):
        st, r = self.client_dev("good")
        self.assertEqual(st, 200)
        self.assertEqual(r["value"], "good")
        self.assertFalse(r["hidden"])
        item = next(i for i in self.suggestions() if i["id"] == NOUR)   # "after a refresh": still listed and marked
        self.assertEqual(item["my_feedback"]["value"], "good")
        self.assertEqual(self.q("SELECT COUNT(*) c FROM feedback")[0]["c"], 1)

    # AC2
    def test_ac2_negative_with_reason_and_comment(self):
        st, r = self.client_dev("bad", reason="skills", comment="Missing GraphQL")
        self.assertEqual(st, 200)
        self.assertTrue(r["hidden"])
        self.assertEqual(r["undo_seconds"], 10)
        self.assertNotIn(NOUR, {i["id"] for i in self.suggestions()})
        row = self.q("SELECT * FROM feedback")[0]
        self.assertEqual((row["reason"], row["comment"]), ("skills", "Missing GraphQL"))

    # AC3
    def test_ac3_reason_and_comment_optional(self):
        st, r = self.client_dev("bad")
        self.assertEqual(st, 200)
        row = self.q("SELECT * FROM feedback")[0]
        self.assertIsNone(row["reason"])
        self.assertIsNone(row["comment"])
        self.assertNotIn(NOUR, {i["id"] for i in self.suggestions()})

    # AC4
    def test_ac4_replace_and_remove(self):
        st, r1 = self.client_dev("good")
        st, r2 = self.client_dev("bad", reason="other")
        self.assertEqual(r1["id"], r2["id"])  # replaced, not duplicated
        self.assertEqual(self.q("SELECT COUNT(*) c FROM feedback")[0]["c"], 1)
        self.assertEqual(self.q("SELECT value FROM feedback")[0]["value"], "bad")
        # clicking the selected button again removes it
        st, _ = self.call(CLIENT_NILE, "DELETE", "/api/feedback/%d" % r2["id"])
        self.assertEqual(st, 200)
        self.assertEqual(self.q("SELECT COUNT(*) c FROM feedback")[0]["c"], 0)
        self.assertIn(NOUR, {i["id"] for i in self.suggestions()})
        # a positive replaced by a negative drops its reason/comment, a negative replaced by a positive too
        self.client_dev("bad", reason="skills", comment="x")
        self.client_dev("good")
        row = self.q("SELECT * FROM feedback")[0]
        self.assertEqual((row["value"], row["reason"], row["comment"]), ("good", None, None))

    # AC5
    def test_ac5_comment_validation(self):
        msg = self.assertError(self.client_dev("bad", comment="x" * 301), "comment_too_long", 400)
        self.assertEqual(msg["en"], "The comment cannot exceed 300 characters")
        self.assertEqual(msg["ar"], "لا يمكن أن يتجاوز التعليق 300 حرف")
        self.assertEqual(self.client_dev("bad", comment="x" * 300)[0], 200)
        # spaces only == empty
        self.client_dev("bad", comment="     \n  ")
        self.assertIsNone(self.q("SELECT comment FROM feedback")[0]["comment"])
        # scripts and links are cleaned
        self.client_dev("bad", comment='ok <script>alert(1)</script> see https://evil.example/x and www.evil.com <b>bold</b>')
        c = self.q("SELECT comment FROM feedback")[0]["comment"]
        self.assertNotIn("script", c.lower())
        self.assertNotIn("alert", c)
        self.assertNotIn("http", c)
        self.assertNotIn("www", c)
        self.assertNotIn("<b>", c)
        self.assertTrue(c.startswith("ok"))
        # an unclosed script tag is dropped as well
        self.client_dev("bad", comment="hi <script>alert(2)")
        self.assertEqual(self.q("SELECT comment FROM feedback")[0]["comment"], "hi")

    # AC6
    def test_ac6_reason_validation(self):
        msg = self.assertError(self.client_dev("bad", reason="because"), "invalid_reason", 400)
        self.assertEqual(msg["en"], "Choose one of the listed reasons")
        self.assertEqual(msg["ar"], "اختر سببًا من الأسباب المعروضة")
        for r in ("skills", "experience", "not_available", "budget", "not_interested", "other"):
            self.assertEqual(self.client_dev("bad", reason=r)[0], 200)
        # no row was created by the invalid request
        self.assertEqual(self.q("SELECT COUNT(*) c FROM feedback")[0]["c"], 1)

    def test_budget_reason_not_offered_to_team_lead_for_developer(self):
        self.assertError(self.give(OMAR_LEAD, "developer", NOUR, "team", 1, "bad", reason="budget"), "invalid_reason")
        self.assertEqual(self.give(OMAR_LEAD, "project", 1, "team", 1, "bad", reason="budget")[0], 200)

    # AC7
    def test_ac7_undo(self):
        st, r = self.client_dev("bad", reason="skills")
        clock.advance(9)
        st, _ = self.call(CLIENT_NILE, "POST", "/api/feedback/%d/undo" % r["id"])
        self.assertEqual(st, 200)
        self.assertEqual(self.q("SELECT COUNT(*) c FROM feedback")[0]["c"], 0)
        self.assertIn(NOUR, {i["id"] for i in self.suggestions()})
        # too late
        st, r = self.client_dev("bad")
        clock.advance(11)
        msg = self.assertError(self.call(CLIENT_NILE, "POST", "/api/feedback/%d/undo" % r["id"]), "undo_failed", 409)
        self.assertEqual(msg["en"], "The action could not be undone. Please try again")
        self.assertEqual(msg["ar"], "تعذر التراجع عن الإجراء، يرجى المحاولة مرة أخرى")
        self.assertEqual(self.q("SELECT COUNT(*) c FROM feedback")[0]["c"], 1)

    def test_undo_only_own_feedback(self):
        st, r = self.client_dev("bad")
        self.assertError(self.call(CLIENT_FINTECH, "POST", "/api/feedback/%d/undo" % r["id"]), "undo_failed")
        self.assertError(self.call(CLIENT_FINTECH, "DELETE", "/api/feedback/%d" % r["id"]), "not_found", 404)

    # AC8
    def test_ac8_hidden_matches_show_again(self):
        self.client_dev("bad", reason="skills", comment="c")
        st, hidden = self.call(CLIENT_NILE, "GET", "/api/feedback/hidden")
        self.assertEqual(len(hidden), 1)
        self.assertEqual(hidden[0]["item_name"], "Nour Khaled")
        self.assertEqual(hidden[0]["context_name"], "E-commerce Platform Rebuild")
        self.call(CLIENT_NILE, "DELETE", "/api/feedback/%d" % hidden[0]["id"])
        self.assertEqual(self.call(CLIENT_NILE, "GET", "/api/feedback/hidden")[1], [])
        self.assertIn(NOUR, {i["id"] for i in self.suggestions()})
        self.assertEqual(self.q("SELECT COUNT(*) c FROM feedback")[0]["c"], 0)  # negative feedback removed

    def test_hidden_list_has_only_negative(self):
        self.client_dev("good", dev=HANA)
        self.client_dev("bad", dev=NOUR)
        self.assertEqual(len(self.call(CLIENT_NILE, "GET", "/api/feedback/hidden")[1]), 1)

    # AC9
    def test_ac9_scope_of_hiding(self):
        self.client_dev("bad", project=1)
        self.assertNotIn(NOUR, {i["id"] for i in self.suggestions(1)})
        # project 3 of the same client (Python/Django/PostgreSQL/React): Nour has PostgreSQL -> still shown
        self.assertIn(NOUR, {i["id"] for i in self.suggestions(3)})
        # other users still see him
        self.assertIn(NOUR, self.lead_candidates())
        self.assertIn(NOUR, {i["id"] for i in self.suggestions(2, user=CLIENT_FINTECH)})
        # still reachable from his public profile (search / platform)
        self.assertEqual(self.call(CLIENT_NILE, "GET", "/api/developers/%d" % NOUR)[0], 200)

    # AC10
    def test_ac10_scope_for_a_team(self):
        st, r = self.give(OMAR_LEAD, "project", 2, "team", 1, "bad", reason="skills")
        self.assertEqual(st, 200)
        team_ids = {i["id"] for i in self.call(OMAR_LEAD, "GET", "/api/recommendations/projects", query={"team_id": "1"})[1]["items"]}
        self.assertNotIn(2, team_ids)
        # (project 2 needs Flutter/Node/AWS, which nobody on the team has, so it was never listed;
        # use project 1 (React, TypeScript match) to prove the "For Me" list is untouched
        self.give(OMAR_LEAD, "project", 1, "team", 1, "bad")
        team_ids = {i["id"] for i in self.call(OMAR_LEAD, "GET", "/api/recommendations/projects", query={"team_id": "1"})[1]["items"]}
        me_ids = {i["id"] for i in self.call(OMAR_LEAD, "GET", "/api/recommendations/projects")[1]["items"]}
        self.assertNotIn(1, team_ids)
        self.assertIn(1, me_ids)

    def test_team_lead_hides_developer_for_his_team_only(self):
        self.give(OMAR_LEAD, "developer", NOUR, "team", 1, "bad", reason="skills")
        self.assertNotIn(NOUR, self.lead_candidates())
        self.assertIn(NOUR, {i["id"] for i in self.suggestions(1)})  # client list untouched

    # AC11
    def test_ac11_not_interested_is_negative_feedback(self):
        st, r = self.give(HANA, "project", 3, "self", 0, "bad", reason="not_interested")
        self.assertEqual(st, 200)
        row = self.q("SELECT * FROM feedback")[0]
        self.assertEqual((row["value"], row["reason"], row["context_type"]), ("bad", "not_interested", "self"))
        ids = {i["id"] for i in self.call(HANA, "GET", "/api/recommendations/projects")[1]["items"]}
        self.assertNotIn(3, ids)
        self.assertIn(1, ids)

    # AC12
    def test_ac12_feedback_is_private(self):
        self.client_dev("bad", reason="skills", comment="secret opinion about Nour")
        self.give(CLIENT_NILE, "team", 1, "project", 1, "bad", comment="secret about team")
        # the subject never sees it: nothing in what developers / team leads can fetch exposes it
        for resp in (self.call(NOUR, "GET", "/api/me"), self.call(NOUR, "GET", "/api/me/invitations"),
                     self.call(NOUR, "GET", "/api/feedback/hidden"), self.call(OMAR_LEAD, "GET", "/api/teams/1"),
                     self.call(CLIENT_FINTECH, "GET", "/api/developers/%d" % NOUR)):
            self.assertNotIn("secret", str(resp))
        self.assertEqual(self.call(NOUR, "GET", "/api/feedback/hidden")[1], [])
        # admin: totals only
        st, t = self.call(ADMIN, "GET", "/api/admin/feedback-totals")
        self.assertEqual(st, 200)
        self.assertEqual(t["by_value"]["bad"], 2)
        self.assertEqual(t["by_reason"]["skills"], 1)
        self.assertNotIn("secret", str(t))
        self.assertNotIn("user", str(t).lower())
        self.assertError(self.call(CLIENT_NILE, "GET", "/api/admin/feedback-totals"), "forbidden", 403)

    # AC13
    def test_ac13_no_effect_on_score(self):
        before = {i["id"]: i["score"] for i in self.suggestions(user=CLIENT_FINTECH, project=2)}
        lead_before = {k: v["score"] for k, v in self.lead_candidates().items()}
        self.client_dev("bad", dev=NOUR, project=1)
        self.client_dev("good", dev=HANA, project=1)
        self.give(OMAR_LEAD, "developer", HANA, "team", 1, "good")
        after = {i["id"]: i["score"] for i in self.suggestions(user=CLIENT_FINTECH, project=2)}
        self.assertEqual(before, after)
        lead_after = {k: v["score"] for k, v in self.lead_candidates().items()}
        # the client's hiding and every feedback leave the Team Lead's list and scores untouched
        self.assertEqual(lead_before, lead_after)
        self.assertEqual(lead_before[HANA], lead_after[HANA])  # positive changes nothing
        # a Team Lead's own negative feedback only hides, it never re-scores the others
        self.give(OMAR_LEAD, "developer", NOUR, "team", 1, "bad")
        lead_hidden = {k: v["score"] for k, v in self.lead_candidates().items()}
        self.assertEqual({k: v for k, v in lead_before.items() if k != NOUR}, lead_hidden)

    # AC14
    def test_ac14_implicit_signals(self):
        st, body = self.call(OMAR_LEAD, "POST", "/api/events",
                             {"type": "opened", "item_type": "developer", "item_id": NOUR, "context_type": "team", "context_id": 1})
        self.assertEqual((st, body), (204, None))  # nothing shown to the user
        self.call(HANA, "POST", "/api/events", {"type": "application_started", "item_type": "project", "item_id": 1,
                                                "context_type": "self", "context_id": 0})
        self.call(OMAR_LEAD, "POST", "/api/teams/1/invitations", {"developer_id": NOUR, "source": "missing_member"})
        types = sorted(e["type"] for e in self.q("SELECT type FROM events"))
        self.assertEqual(types, ["application_started", "invitation_sent", "opened"])
        self.assertError(self.call(OMAR_LEAD, "POST", "/api/events", {"type": "nonsense"}), "invalid_request")

    # AC15
    def test_ac15_item_no_longer_available(self):
        self.x("UPDATE projects SET status='Closed' WHERE id=3")
        self.assertEqual(self.give(HANA, "project", 3, "self", 0, "bad", reason="other")[0], 200)
        self.x("UPDATE users SET status='Suspended' WHERE id=?", NOUR)  # candidate no longer visible
        self.assertEqual(self.client_dev("bad")[0], 200)
        self.assertEqual(self.q("SELECT COUNT(*) c FROM feedback")[0]["c"], 2)

    # AC16
    def test_ac16_limits(self):
        for i in range(60):
            st, _ = self.client_dev("good" if i % 2 else "bad")
            self.assertEqual(st, 200, i)
        msg = self.assertError(self.client_dev("good"), "too_many_feedbacks", 429)
        self.assertEqual(msg["en"], "You sent too many feedbacks. Try again later")
        self.assertEqual(msg["ar"], "أرسلت تقييمات كثيرة، حاول لاحقًا")
        # another user is not affected
        self.assertEqual(self.give(CLIENT_FINTECH, "developer", NOUR, "project", 2, "good")[0], 200)
        # window slides after one hour
        clock.advance(3601)
        self.assertEqual(self.client_dev("good")[0], 200)

    def test_ac16_suspended_account(self):
        self.x("UPDATE users SET status='Suspended' WHERE id=?", CLIENT_NILE)
        msg = self.assertError(self.client_dev("good"), "account_suspended", 403)
        self.assertEqual(msg["en"], "Your account is suspended and cannot send feedback")
        self.assertEqual(msg["ar"], "حسابك موقوف ولا يمكنه إرسال تقييمات")
        self.assertEqual(self.q("SELECT COUNT(*) c FROM feedback")[0]["c"], 0)

    def test_invalid_requests_do_not_consume_the_rate_limit(self):
        for _ in range(70):
            self.client_dev("bad", comment="x" * 400)
        self.assertEqual(self.client_dev("good")[0], 200)

    # AC17
    def test_ac17_retention_and_deletion(self):
        self.client_dev("bad", dev=NOUR, comment="old comment")
        clock.advance(366 * 86400)
        self.client_dev("bad", dev=HANA, comment="new comment")  # triggers the purge
        rows = {r["item_id"]: r["comment"] for r in self.q("SELECT item_id, comment FROM feedback")}
        self.assertIsNone(rows[NOUR])
        self.assertEqual(rows[HANA], "new comment")
        # account deletion removes the user's comments
        self.assertEqual(self.call(CLIENT_NILE, "DELETE", "/api/me")[0], 200)
        self.assertEqual(self.q("SELECT COUNT(*) c FROM feedback WHERE comment IS NOT NULL")[0]["c"], 0)
        self.assertError(self.call(CLIENT_NILE, "GET", "/api/me"), "unauthorized", 401)

    # AC18
    def test_ac18_failure_does_not_hide(self):
        import io, contextlib
        from devsync import feedback as fbmod
        orig = fbmod.submit
        fbmod.submit = lambda *a, **k: 1 / 0
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                resp = self.client_dev("bad")
        finally:
            fbmod.submit = orig
        msg = self.assertError(resp, "save_failed", 500)
        self.assertEqual(msg["en"], "Your feedback could not be saved. Please try again")
        self.assertEqual(msg["ar"], "تعذر حفظ تقييمك، يرجى المحاولة مرة أخرى")
        self.assertIn(NOUR, {i["id"] for i in self.suggestions()})  # item is not hidden

    def test_ac18_failed_undo_message(self):
        import io, contextlib
        from devsync import feedback as fbmod
        st, r = self.client_dev("bad")
        orig = fbmod.undo
        fbmod.undo = lambda *a, **k: 1 / 0
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                resp = self.call(CLIENT_NILE, "POST", "/api/feedback/%d/undo" % r["id"])
        finally:
            fbmod.undo = orig
        self.assertError(resp, "undo_failed", 500)

    # extras --------------------------------------------------------------
    def test_feedback_only_for_users_who_see_the_item(self):
        # Fintech does not own project 1
        self.assertError(self.give(CLIENT_FINTECH, "developer", NOUR, "project", 1, "good"), "forbidden", 403)
        # a team member who is not the lead cannot rate for the team
        self.assertError(self.give(SALMA_MEMBER, "developer", NOUR, "team", 1, "good"), "forbidden", 403)
        # a developer cannot rate a developer
        self.assertError(self.give(HANA, "developer", NOUR, "self", 0, "good"), "invalid_request", 400)
        # a client has no 'self' project recommendations
        self.assertError(self.give(CLIENT_NILE, "project", 1, "self", 0, "good"), "forbidden", 403)
        self.assertError(self.give(CLIENT_NILE, "developer", 99999, "project", 1, "good"), "not_found", 404)

    def test_client_feedback_is_per_project(self):
        self.client_dev("bad", project=1)
        self.client_dev("good", project=3)
        rows = self.q("SELECT context_id, value FROM feedback ORDER BY context_id")
        self.assertEqual([(r["context_id"], r["value"]) for r in rows], [(1, "bad"), (3, "good")])

    def test_team_item_feedback_from_client(self):
        items = self.suggestions(project=1)
        self.assertIn(("team", 1), {(i["kind"], i["id"]) for i in items})
        self.give(CLIENT_NILE, "team", 1, "project", 1, "bad", reason="experience")
        self.assertNotIn(("team", 1), {(i["kind"], i["id"]) for i in self.suggestions(project=1)})

    def test_malformed_payloads(self):
        for body in ({}, {"item_type": "developer"}, {"item_type": "x", "item_id": 1, "context_type": "project",
                                                          "context_id": 1, "value": "good"},
                     {"item_type": "developer", "item_id": "14", "context_type": "project", "context_id": 1, "value": "good"},
                     {"item_type": "developer", "item_id": 14, "context_type": "project", "context_id": 1, "value": "meh"}):
            self.assertError(self.call(CLIENT_NILE, "PUT", "/api/feedback", body), "invalid_request", 400)
        self.assertError(self.client_dev("bad", comment=123), "invalid_request")


if __name__ == "__main__":
    unittest.main()
