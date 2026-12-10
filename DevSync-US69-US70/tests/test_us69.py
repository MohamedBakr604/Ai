"""DEVSYNC-US-69 - one test per acceptance criterion (AC1..AC19) plus extras."""
import unittest

from helpers import *  # noqa: F401,F403
from devsync import matching


def analysis(self, user=OMAR_LEAD, team=TEAM_PIXEL, target=None, page=1):
    target = {"type": "project", "project_id": 1} if target is None else target
    return self.call(user, "POST", "/api/teams/%d/analysis" % team, {"target": target, "page": page})


class US69(ApiTestCase):
    analyze = analysis

    # AC1
    def test_ac1_happy_path(self):
        st, r = self.analyze()
        self.assertEqual(st, 200)
        # project 1 needs React, TypeScript, Node.js, PostgreSQL, Docker; Omar covers React+TypeScript
        self.assertEqual(r["summary"], {"covered": 2, "total": 5})
        self.assertEqual({c["skill"] for c in r["covered"]}, {"React", "TypeScript"})
        self.assertEqual({c["skill"] for c in r["missing"]}, {"Node.js", "PostgreSQL", "Docker"})
        self.assertEqual(r["covered"][0]["members"][0]["name"], "Omar Hassan")
        scores = [c["score"] for c in r["candidates"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(r["candidates"][0]["id"], NOUR)  # covers all 3 missing skills
        c = r["candidates"][0]
        for key in ("name", "photo", "headline", "covered_skills", "score", "availability",
                    "years_experience", "marks"):
            self.assertIn(key, c)
        self.assertEqual(sorted(c["covered_skills"]), ["Docker", "Node.js", "PostgreSQL"])

    # AC2
    def test_ac2_only_team_lead(self):
        self.assertFalse(self.call(SALMA_MEMBER, "GET", "/api/teams/1")[1]["show_find_missing"])
        self.assertTrue(self.call(OMAR_LEAD, "GET", "/api/teams/1")[1]["show_find_missing"])
        msg = self.assertError(self.analyze(user=SALMA_MEMBER), "not_team_lead", 403)
        self.assertEqual(msg["en"], "Only the Team Lead can use this feature")
        self.assertEqual(msg["ar"], "يمكن لقائد الفريق فقط استخدام هذه الميزة")

    # AC3
    def test_ac3_full_team(self):
        page = self.call(RANA_FULL_LEAD, "GET", "/api/teams/2")[1]
        self.assertTrue(page["find_missing_disabled"])
        self.assertEqual(page["member_count"], 10)
        msg = self.assertError(self.analyze(user=RANA_FULL_LEAD, team=TEAM_FULL), "team_full", 409)
        self.assertEqual(msg["en"], "Your team has reached the maximum number of members")
        self.assertEqual(msg["ar"], "وصل فريقك إلى الحد الأقصى لعدد الأعضاء")

    def test_full_team_counts_only_active_members(self):
        self.x("UPDATE team_members SET status='left' WHERE team_id=2 AND user_id=31")
        st, _ = self.analyze(user=RANA_FULL_LEAD, team=TEAM_FULL, target={"type": "skills", "skill_ids": [SK["Java"]]})
        self.assertEqual(st, 200)

    # AC4
    def test_ac4_inactive_team_can_use(self):
        page = self.call(TAMER_SOLO_LEAD, "GET", "/api/teams/3")[1]
        self.assertFalse(page["active"])
        self.assertTrue(page["show_find_missing"])
        st, r = self.analyze(user=TAMER_SOLO_LEAD, team=TEAM_SOLO, target={"type": "skills", "skill_ids": [SK["React"]]})
        self.assertEqual(st, 200)

    # AC5
    def test_ac5_manual_skills_and_nothing_saved(self):
        before = {t: self.q("SELECT COUNT(*) c FROM %s" % t)[0]["c"]
                  for t in ("feedback", "invitations", "team_applications", "events")}
        st, r = self.analyze(target={"type": "skills", "skill_ids": [SK["Node.js"], SK["Docker"], SK["React"]]})
        self.assertEqual(st, 200)
        self.assertEqual(r["summary"], {"covered": 1, "total": 3})
        self.assertEqual(r["target"]["type"], "skills")
        after = {t: self.q("SELECT COUNT(*) c FROM %s" % t)[0]["c"] for t in before}
        self.assertEqual(before, after)

    # AC6
    def test_ac6_target_validation(self):
        for target in (None, {}, {"type": "skills", "skill_ids": []}, {"type": "project"}, {"type": "bogus"}):
            msg = self.assertError(self.analyze(target={} if target is None else target), "choose_target", 400)
        self.assertEqual(msg["en"], "Choose a project or at least one skill")
        self.assertEqual(msg["ar"], "اختر مشروعًا أو مهارة واحدة على الأقل")
        msg = self.assertError(self.analyze(target={"type": "skills", "skill_ids": [1, 2, 3, 4, 5, 6]}),
                               "too_many_skills", 400)
        self.assertEqual(msg["ar"], "يمكنك اختيار 5 مهارات كحد أقصى")
        # exactly 5 is fine, duplicates are not counted twice
        self.assertEqual(self.analyze(target={"type": "skills", "skill_ids": [1, 2, 3, 4, 5]})[0], 200)
        self.assertEqual(self.analyze(target={"type": "skills", "skill_ids": [1, 1, 1, 2, 2, 3]})[0], 200)

    # AC7
    def test_ac7_project_list(self):
        st, projects = self.call(OMAR_LEAD, "GET", "/api/teams/1/projects")
        ids = {p["id"] for p in projects}
        self.assertNotIn(5, ids)   # already applied
        self.assertNotIn(6, ids)   # rejected
        self.assertNotIn(3, ids)   # accepts individuals only
        self.assertNotIn(4, ids)   # closed
        self.assertIn(1, ids)
        # chosen project closed before the click
        self.x("UPDATE projects SET status='Closed' WHERE id=1")
        msg = self.assertError(self.analyze(), "project_not_open", 409)
        self.assertEqual(msg["en"], "This project is no longer open")
        self.assertEqual(msg["ar"], "لم يعد هذا المشروع مفتوحًا")

    # AC8
    def test_ac8_how_skills_are_covered(self):
        st, r = self.analyze(target={"type": "skills", "skill_ids": [SK["React"], SK["Node.js"], SK["Figma"]]})
        covered = {c["skill"] for c in r["covered"]}
        missing = {c["skill"] for c in r["missing"]}
        self.assertEqual(covered, {"React", "Figma"})
        # Karim (Node.js) LEFT the team; Laila (Node.js) only has a PENDING invitation -> still missing
        self.assertEqual(missing, {"Node.js"})
        # a skill held by 2 active members lists both
        self.x("INSERT INTO user_skills VALUES(11, ?)", SK["React"])
        st, r = self.analyze(target={"type": "skills", "skill_ids": [SK["React"]]})
        self.assertEqual(len(r["covered"][0]["members"]), 2)

    # AC9
    def test_ac9_nothing_missing(self):
        st, r = self.analyze(target={"type": "project", "project_id": 7})  # React + Figma
        self.assertTrue(r["all_covered"])
        self.assertEqual(r["missing"], [])
        self.assertEqual(r["candidates"], [])
        self.assertEqual(r["summary"], {"covered": 2, "total": 2})

    # AC10
    def test_ac10_who_appears(self):
        st, r = self.analyze()
        ids = {c["id"] for c in r["candidates"]}
        self.assertNotIn(OMAR_LEAD, ids)          # the user himself
        self.assertNotIn(SALMA_MEMBER, ids)       # active member
        self.assertNotIn(LAILA_PENDING, ids)      # pending invitation
        self.assertNotIn(ALI_INCOMPLETE, ids)     # incomplete profile
        self.assertNotIn(MOSTAFA_SUSPENDED, ids)  # suspended account
        self.assertNotIn(DINA_OPTED_OUT, ids)     # opted out (AC19)
        # covers no missing skill -> not listed (Rana: Java/Spring Boot)
        self.assertNotIn(RANA_FULL_LEAD, ids)
        # Karim LEFT the team, he may appear again
        self.assertIn(KARIM_LEFT, ids)
        # developers of other teams may appear
        st, r2 = self.analyze(target={"type": "skills", "skill_ids": [SK["Java"]]})
        self.assertIn(RANA_FULL_LEAD, {c["id"] for c in r2["candidates"]})

    # AC11
    def test_ac11_availability_does_not_remove(self):
        st, r = self.analyze()
        by = {c["id"]: c for c in r["candidates"]}
        self.assertIn(MARIAM, by)
        self.assertTrue(by[MARIAM]["marks"]["unavailable"])
        self.assertIn(YOUSSEF, by)
        self.assertTrue(by[YOUSSEF]["marks"]["at_limit"])
        self.assertTrue(by[NOUR]["marks"]["verified"])
        # same coverage and profile, only availability differs -> lower score
        self.assertLess(matching.score_candidate(.5, "Unavailable", 0, 5, 70), matching.score_candidate(.5, "Available", 0, 5, 70))
        self.assertLess(matching.score_candidate(.5, "Available", 3, 5, 70), matching.score_candidate(.5, "Available", 2, 5, 70))

    # AC12
    def test_ac12_score_and_ranking(self):
        a = matching.score_candidate(1.0, "Available", 0, 5, 70)
        b = matching.score_candidate(0.5, "Available", 0, 5, 70)
        self.assertGreater(a, b)
        self.assertEqual(a, matching.score_candidate(1.0, "Available", 0, 5, 70))  # deterministic
        for ratio in (0, .3, 1):
            s = matching.score_candidate(ratio, "Available", 0, 99, 100)
            self.assertTrue(0 <= s <= 100)
        self.assertEqual(matching.score_candidate(1, "Available", 0, 10, 100), 100)
        self.assertEqual(sum(matching.WEIGHTS.values()), 100)
        st, r1 = self.analyze()
        st, r2 = self.analyze()
        self.assertEqual(r1, r2)

    def test_ac12_tie_break_by_profile_update(self):
        for uid in (14, 15, 16, 17):
            self.x("UPDATE dev_profiles SET years_experience=5, profile_quality=50, availability='Available', "
                   "active_projects=0 WHERE user_id=?", uid)
        self.x("DELETE FROM user_skills WHERE user_id IN (14,15,16,17)")
        for uid in (14, 15, 16, 17):
            self.x("INSERT INTO user_skills VALUES(?,?)", uid, SK["Docker"])
        self.x("UPDATE dev_profiles SET updated_at=1 WHERE user_id=14")
        self.x("UPDATE dev_profiles SET updated_at=9999999999 WHERE user_id=16")
        st, r = self.analyze(target={"type": "skills", "skill_ids": [SK["Docker"]]})
        order = [c["id"] for c in r["candidates"] if c["id"] in (14, 15, 16, 17)]
        self.assertEqual(len({c["score"] for c in r["candidates"] if c["id"] in (14, 15, 16, 17)}), 1)
        self.assertEqual(order[0], 16)
        self.assertEqual(order[-1], 14)

    # AC13
    def test_ac13_invite_from_list(self):
        st, r = self.call(OMAR_LEAD, "POST", "/api/teams/1/invitations", {"developer_id": NOUR, "source": "missing_member"})
        self.assertEqual(st, 201)
        # now the developer has a pending invitation: second attempt is refused with the spec message
        msg = self.assertError(self.call(OMAR_LEAD, "POST", "/api/teams/1/invitations", {"developer_id": NOUR}),
                               "already_invited", 409)
        self.assertEqual(msg["en"], "This developer already has a pending invitation")
        self.assertEqual(msg["ar"], "لدى هذا المطور دعوة معلقة بالفعل")
        # and he disappears from the list
        st, r = self.analyze()
        self.assertNotIn(NOUR, {c["id"] for c in r["candidates"]})
        # only the lead may invite
        self.assertError(self.call(SALMA_MEMBER, "POST", "/api/teams/1/invitations", {"developer_id": HANA}), "not_team_lead")

    # AC14
    def test_ac14_developer_does_not_see_source(self):
        self.call(OMAR_LEAD, "POST", "/api/teams/1/invitations", {"developer_id": HANA, "source": "missing_member"})
        st, invs = self.call(HANA, "GET", "/api/me/invitations")
        self.assertEqual(len(invs), 1)
        self.assertEqual(set(invs[0]), {"id", "team_id", "team_name", "status"})
        self.assertNotIn("source", str(invs).lower())
        self.assertNotIn("suggest", str(invs).lower())
        # internal measurement still recorded (US-70 implicit signal)
        self.assertEqual(self.q("SELECT COUNT(*) c FROM events WHERE type='invitation_sent'")[0]["c"], 1)

    # AC15
    def test_ac15_fairness(self):
        base = dict(name="A", gender="f", country="EG")
        for uid, name, gender, country, photo in ((50, "Twin One", "female", "EG", "a.png"),
                                                  (51, "Twin Two", "male", "US", None)):
            self.x("INSERT INTO users(id,name,role,status,photo,gender,country) VALUES(?,?,'developer','Active',?,?,?)",
                   uid, name, photo, gender, country)
            self.x("INSERT INTO dev_profiles VALUES(?,?,?,?,?,?,?,?,?,?)", uid, "same", 5, "Available", 0, 1, 66, 0, 1, 12345)
            self.x("INSERT INTO user_skills VALUES(?,?)", uid, SK["Docker"])
        st, r = self.analyze(target={"type": "skills", "skill_ids": [SK["Docker"]]})
        sc = {c["id"]: c["score"] for c in r["candidates"]}
        self.assertEqual(sc[50], sc[51])

    # AC16
    def test_ac16_size_of_list(self):
        for uid in range(100, 135):  # 35 extra Docker developers
            self.x("INSERT INTO users(id,name,role,status) VALUES(?,?,'developer','Active')", uid, "Dev %d" % uid)
            self.x("INSERT INTO dev_profiles VALUES(?,?,?,?,?,?,?,?,?,?)", uid, "h", 3, "Available", 0, 1, 50, 0, 1, 1)
            self.x("INSERT INTO user_skills VALUES(?,?)", uid, SK["Docker"])
        tgt = {"type": "skills", "skill_ids": [SK["Docker"]]}
        st, p1 = self.analyze(target=tgt, page=1)
        st, p2 = self.analyze(target=tgt, page=2)
        st, p3 = self.analyze(target=tgt, page=3)
        self.assertEqual((len(p1["candidates"]), len(p2["candidates"]), len(p3["candidates"])), (10, 10, 0))
        self.assertEqual(p1["total_candidates"], 20)
        self.assertEqual(p1["total_pages"], 2)
        self.assertFalse({c["id"] for c in p1["candidates"]} & {c["id"] for c in p2["candidates"]})

    # AC17
    def test_ac17_no_candidate(self):
        self.x("DELETE FROM user_skills WHERE skill_id IN (?,?,?)", SK["Node.js"], SK["PostgreSQL"], SK["Docker"])
        st, r = self.analyze()
        self.assertEqual(st, 200)
        self.assertEqual(r["candidates"], [])
        self.assertFalse(r["all_covered"])
        self.assertEqual(r["total_candidates"], 0)

    # AC18
    def test_ac18_failure(self):
        from devsync import teams
        orig = teams.analyze
        try:
            teams.analyze = lambda *a, **k: 1 / 0
            import io, contextlib
            with contextlib.redirect_stderr(io.StringIO()):
                resp = self.call(OMAR_LEAD, "POST", "/api/teams/1/analysis", {"target": {"type": "project", "project_id": 1}})
            msg = self.assertError(resp, "analysis_failed", 500)
        finally:
            teams.analyze = orig
        self.assertEqual(msg["en"], "The analysis could not be completed. Please try again later")
        self.assertEqual(msg["ar"], "تعذر إكمال التحليل، يرجى المحاولة لاحقًا")

    # AC19
    def test_ac19_opted_out_developer(self):
        st, r = self.analyze()
        self.assertNotIn(DINA_OPTED_OUT, {c["id"] for c in r["candidates"]})
        # still reachable directly: direct invitations are allowed
        self.assertEqual(self.call(OMAR_LEAD, "POST", "/api/teams/1/invitations", {"developer_id": DINA_OPTED_OUT})[0], 201)
        # and she shows up again once she opts back in (and is not invited)
        self.x("UPDATE invitations SET status='declined'")
        self.x("UPDATE dev_profiles SET appear_in_recommendations=1 WHERE user_id=?", DINA_OPTED_OUT)
        st, r = self.analyze()
        self.assertIn(DINA_OPTED_OUT, {c["id"] for c in r["candidates"]})

    # extras ------------------------------------------------------------
    def test_disbanded_team_rejected(self):
        self.x("UPDATE teams SET disbanded=1 WHERE id=1")
        self.assertError(self.analyze(), "team_disbanded", 409)
        self.assertFalse(self.call(OMAR_LEAD, "GET", "/api/teams/1")[1]["show_find_missing"])

    def test_applied_project_rejected_when_posted_directly(self):
        self.assertError(self.analyze(target={"type": "project", "project_id": 5}), "project_not_open")

    def test_requires_sign_in(self):
        self.assertError(self.call(None, "POST", "/api/teams/1/analysis", {}), "unauthorized", 401)

    def test_unknown_skill_rejected(self):
        self.assertError(self.analyze(target={"type": "skills", "skill_ids": [9999]}), "invalid_request", 400)


if __name__ == "__main__":
    unittest.main()
