# pyright: reportOptionalSubscript=false
"""Business rule tests of ExamHall (E1-E20). Run: python -m unittest discover -s tests -v"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database  # noqa: E402
from data.seed import seed  # noqa: E402
from logic import core  # noqa: E402
from logic.exceptions import ValidationError  # noqa: E402
from logic.hub import ExamHallHub  # noqa: E402

ADMIN = 1


class HubTest(unittest.TestCase):
    path: str
    hub: ExamHallHub

    @classmethod
    def setUpClass(cls):
        cls.path = os.path.join(tempfile.mkdtemp(), "t.db")
        seed(cls.path)
        cls.hub = ExamHallHub(Database(cls.path))

    def setUp(self):
        self.db = self.hub.db
        self.course = self.db.row("SELECT * FROM courses WHERE code = 'MATH101'")
        assert self.course is not None
        self.owner = self.course["examiner_id"]
        self.student = self.db.value("SELECT student_id FROM enrollments WHERE course_id = ? ORDER BY student_id LIMIT 1", [self.course["id"]])

    def fresh_exam(self, **over) -> int:
        """A published exam open now with 4 auto questions and 1 essay, owned by the MATH101 examiner."""
        qs = [r["id"] for r in self.db.rows("SELECT id FROM questions WHERE course_id = ? AND kind IN ('single','truefalse','numeric') AND status = 'active' LIMIT 4", [self.course["id"]])]
        data = {"course_id": self.course["id"], "title": "Test exam " + core.stamp(), "minutes": 30, "attempts_allowed": 1, "pass_pct": 50, "show_answers": "after_submit",
                "opens": core.stamp(core.now() - timedelta(hours=1)), "closes": core.stamp(core.now() + timedelta(days=1))}
        data.update(over)
        eid = int(self.hub.save_exam(self.owner, data)["id"])
        self.hub.exam_add_questions(self.owner, eid, qs)
        self.hub.set_exam_status(self.owner, eid, "published")
        return eid

    def fresh_student(self) -> int:
        sid = self.db.insert("users", {"name": "Test Student", "email": f"t{core.now().timestamp()}@x.edu", "role": "student", "created": core.stamp()})
        self.db.insert("enrollments", {"course_id": self.course["id"], "student_id": sid})
        return sid

    def rule(self, fn, rule: str | None = None):
        with self.assertRaises(ValidationError) as ctx:
            fn()
        if rule:
            self.assertEqual(ctx.exception.rule, rule)

    # E1
    def test_e1_window_enrolment_and_code(self):
        eid = self.fresh_exam(access_code="SECRET")
        sid = self.fresh_student()
        self.rule(lambda: self.hub.start_attempt(sid, eid, "wrong"), "E1")
        self.assertTrue(self.hub.start_attempt(sid, eid, "SECRET")["attempt"])
        outsider = self.db.insert("users", {"name": "Outsider", "email": "o@x.edu", "role": "student", "created": core.stamp()})
        self.rule(lambda: self.hub.start_attempt(outsider, eid, "SECRET"), "E1")
        late = self.fresh_exam(opens=core.stamp(core.now() + timedelta(hours=2)), closes=core.stamp(core.now() + timedelta(hours=5)))
        self.rule(lambda: self.hub.start_attempt(sid, late), "E1")

    # E2
    def test_e2_attempt_limit_and_resume(self):
        eid = self.fresh_exam()
        sid = self.fresh_student()
        first = self.hub.start_attempt(sid, eid)
        self.assertTrue(self.hub.start_attempt(sid, eid)["resumed"])
        self.hub.submit_attempt(sid, first["attempt"])
        self.rule(lambda: self.hub.start_attempt(sid, eid), "E2")

    # E3, E12
    def test_e3_e12_deadline_and_extra_time(self):
        start = core.now()
        closes = start + timedelta(days=1)
        self.assertEqual(core.deadline(start, 40, 0, closes), start + timedelta(minutes=40))
        self.assertEqual(core.deadline(start, 40, 50, closes), start + timedelta(minutes=60))
        self.assertEqual(core.deadline(start, 40, 0, start + timedelta(minutes=10)), start + timedelta(minutes=10))
        eid = self.fresh_exam()
        sid = self.fresh_student()
        self.hub.set_accommodation(self.owner, eid, sid, 50, 1, "test")
        att = self.hub.start_attempt(sid, eid)["attempt"]
        row = self.db.row("SELECT started, deadline FROM attempts WHERE id = ?", [att])
        assert row is not None
        self.assertEqual((core.parse(row["deadline"]) - core.parse(row["started"])).total_seconds(), 45 * 60)
        self.assertEqual(self.hub.allowed_attempts(eid, sid), 2)

    # E4
    def test_e4_late_save_is_refused_and_autosubmitted(self):
        eid = self.fresh_exam()
        sid = self.fresh_student()
        att = self.hub.start_attempt(sid, eid)["attempt"]
        self.db.update("attempts", att, {"deadline": core.stamp(core.now() - timedelta(minutes=5))})
        qid = self.db.value("SELECT question_id FROM attempt_questions WHERE attempt_id = ? LIMIT 1", [att])
        self.rule(lambda: self.hub.save_answer(sid, att, qid, "1", False), "E4")
        self.assertEqual(self.hub.attempt_state(sid, att)["attempt"]["status"], "graded")

    # E5
    def test_e5_same_order_after_reload(self):
        a = core.shuffled(list(range(20)), 7, 3)
        self.assertEqual(a, core.shuffled(list(range(20)), 7, 3))
        self.assertNotEqual(a, core.shuffled(list(range(20)), 8, 3))

    # E6
    def test_e6_pool_needs_enough_questions(self):
        eid = int(self.hub.save_exam(self.owner, {"course_id": self.course["id"], "title": "Pool exam", "minutes": 20, "opens": core.stamp(), "closes": core.stamp(core.now() + timedelta(days=1))})["id"])
        self.rule(lambda: self.hub.exam_add_pool(self.owner, eid, "limits", "", 30, 1), "E6")
        self.hub.exam_add_pool(self.owner, eid, "limits", "", 2, 1)
        self.assertEqual(self.hub.exam_summary(eid)["question_count"], 2)

    # E7, E8
    def test_e7_e8_marking(self):
        self.assertEqual(core.mark("single", 2, "5", {5}, None, 0, [], 0.25), 2)
        self.assertEqual(core.mark("single", 2, "4", {5}, None, 0, [], 0.25), -0.5)
        self.assertEqual(core.mark("multi", 3, "1,2", {1, 2, 3}, None, 0, [], 0), 2.0)
        self.assertEqual(core.mark("multi", 3, "1,9", {1, 2, 3}, None, 0, [], 0), 0.0)
        self.assertEqual(core.mark("numeric", 1, "3.14", set(), 3.1416, 0.01, [], 0), 1)
        self.assertEqual(core.mark("short", 1, " Mitosis. ", set(), None, 0, ["mitosis"], 0), 1)
        self.assertIsNone(core.mark("essay", 5, "text", set(), None, 0, [], 0))

    def test_e8_score_never_below_zero(self):
        eid = self.fresh_exam(negative_marking=0.5)
        sid = self.fresh_student()
        att = self.hub.start_attempt(sid, eid)["attempt"]
        for r in self.db.rows("SELECT question_id FROM attempt_questions WHERE attempt_id = ?", [att]):
            self.hub.save_answer(sid, att, r["question_id"], "999999", False)
        res = self.hub.submit_attempt(sid, att)
        self.assertEqual(res["attempt"]["score"], 0)

    # E9, E10
    def test_e9_e10_essay_waits_for_examiner(self):
        essay = self.db.value("SELECT id FROM questions WHERE course_id = ? AND kind = 'essay' LIMIT 1", [self.course["id"]])
        eid = self.fresh_exam()
        self.db.run("UPDATE exams SET status = 'draft' WHERE id = ?", [eid])
        self.hub.exam_add_questions(self.owner, eid, [essay])
        self.hub.set_exam_status(self.owner, eid, "published")
        sid = self.fresh_student()
        att = self.hub.start_attempt(sid, eid)["attempt"]
        res = self.hub.submit_attempt(sid, att)
        self.assertEqual(res["attempt"]["status"], "submitted")
        self.rule(lambda: self.hub.mark_answer(self.owner, att, essay, 99, ""), "E9")
        out = self.hub.mark_answer(self.owner, att, essay, 3, "ok")
        self.assertEqual(out["attempt"]["status"], "graded")

    # E11
    def test_e11_autosave_keeps_flag(self):
        eid = self.fresh_exam()
        sid = self.fresh_student()
        att = self.hub.start_attempt(sid, eid)["attempt"]
        qid = self.db.value("SELECT question_id FROM attempt_questions WHERE attempt_id = ? LIMIT 1", [att])
        self.hub.save_answer(sid, att, qid, "7", True)
        st = self.hub.attempt_state(sid, att)
        self.assertEqual(st["flagged"], 1)
        self.assertEqual(st["answered"], 1)

    # E13
    def test_e13_flags_review_and_void(self):
        eid = self.fresh_exam()
        sid = self.fresh_student()
        att = self.hub.start_attempt(sid, eid)["attempt"]
        out = {}
        for _ in range(3):
            out = self.hub.add_flag(sid, att, "tab switch")
        self.assertTrue(out["review"])
        for _ in range(3):
            out = self.hub.add_flag(sid, att, "copy")
        self.assertTrue(out["void"])
        self.assertEqual(self.db.value("SELECT status FROM attempts WHERE id = ?", [att], ""), "void")

    # E14
    def test_e14_answers_visibility(self):
        eid = self.fresh_exam(show_answers="after_close")
        sid = self.fresh_student()
        att = self.hub.start_attempt(sid, eid)["attempt"]
        res = self.hub.submit_attempt(sid, att)
        self.assertFalse(res["visible"])
        self.assertTrue(self.hub.result(self.owner, att)["visible"])
        eid2 = self.fresh_exam(show_answers="after_submit")
        sid2 = self.fresh_student()
        res2 = self.hub.submit_attempt(sid2, self.hub.start_attempt(sid2, eid2)["attempt"])
        self.assertTrue(res2["visible"])

    # E15
    def test_e15_regrade_rules(self):
        row = self.db.row("SELECT a.attempt_id, a.question_id FROM answers a JOIN attempts t ON t.id = a.attempt_id JOIN questions q ON q.id = a.question_id WHERE t.status = 'graded' AND q.kind = 'essay' AND NOT EXISTS (SELECT 1 FROM regrades r WHERE r.attempt_id = a.attempt_id AND r.question_id = a.question_id) LIMIT 1")
        assert row is not None
        sid = self.db.value("SELECT student_id FROM attempts WHERE id = ?", [row["attempt_id"]])
        self.rule(lambda: self.hub.request_regrade(sid, row["attempt_id"], row["question_id"], "short"), "E15")
        rid = self.hub.request_regrade(sid, row["attempt_id"], row["question_id"], "Please check my rubric points again.")["id"]
        self.rule(lambda: self.hub.request_regrade(sid, row["attempt_id"], row["question_id"], "Please check my rubric points again."), "E15")
        self.hub.decide_regrade(ADMIN, rid, False, 0, "Score stands.")
        self.assertEqual(self.db.value("SELECT status FROM regrades WHERE id = ?", [rid], ""), "rejected")

    # E16
    def test_e16_published_exam_is_locked(self):
        eid = self.fresh_exam()
        qid = self.db.value("SELECT question_id FROM exam_questions WHERE exam_id = ? LIMIT 1", [eid])
        self.rule(lambda: self.hub.exam_remove_question(self.owner, eid, qid), "E16")
        out = self.hub.retire_question(self.owner, qid)
        self.assertTrue(out["retired"])
        sid = self.fresh_student()
        self.hub.start_attempt(sid, eid)
        self.rule(lambda: self.hub.save_exam(self.owner, {"id": eid, "course_id": self.course["id"], "title": "Changed title", "minutes": 20, "opens": core.stamp(), "closes": core.stamp(core.now() + timedelta(days=1))}), "E16")

    # E17
    def test_e17_publish_checks(self):
        eid = int(self.hub.save_exam(self.owner, {"course_id": self.course["id"], "title": "Empty exam", "minutes": 20, "opens": core.stamp(), "closes": core.stamp(core.now() + timedelta(days=1))})["id"])
        self.rule(lambda: self.hub.set_exam_status(self.owner, eid, "published"), "E17")
        self.rule(lambda: self.hub.save_exam(self.owner, {"course_id": self.course["id"], "title": "Bad window", "minutes": 20, "opens": core.stamp(core.now() + timedelta(days=2)), "closes": core.stamp()}), "E17")

    # E18
    def test_e18_certificate_for_certificate_exam(self):
        eid = self.fresh_exam(title="MATH101 Certificate exam", pass_pct=0)
        sid = self.fresh_student()
        att = self.hub.start_attempt(sid, eid)["attempt"]
        self.hub.submit_attempt(sid, att)
        self.assertTrue(self.hub.result(sid, att)["certificate"])
        self.assertEqual(self.db.value("SELECT COUNT(*) FROM certificates WHERE attempt_id = ?", [att]), 1)

    # E19
    def test_e19_live_points(self):
        self.assertEqual(core.live_points(True, 0, 20, 0), 1000)
        self.assertEqual(core.live_points(True, 20000, 20, 0), 500)
        self.assertEqual(core.live_points(True, 0, 20, 3), 1300)
        self.assertEqual(core.live_points(True, 0, 20, 9), 1500)
        self.assertEqual(core.live_points(False, 0, 20, 3), 0)

    # E20
    def test_e20_live_flow_one_answer_per_question(self):
        qs = [r["id"] for r in self.db.rows("SELECT id FROM questions WHERE course_id = ? AND kind = 'single' LIMIT 3", [self.course["id"]])]
        out = self.hub.create_live(self.owner, self.course["id"], "Test live", qs, 20)
        self.assertEqual(len(out["pin"]), 6)
        sid = self.student
        self.hub.join_live(sid, out["pin"], "Zed")
        self.rule(lambda: self.hub.live_answer(sid, out["id"], 1, 100), "E20")
        view = self.hub.live_step(self.owner, out["id"], "start")
        opt = view["question"]["options"][0]["id"]
        self.hub.live_answer(sid, out["id"], opt, 2000)
        self.rule(lambda: self.hub.live_answer(sid, out["id"], opt, 2500), "E20")
        self.rule(lambda: self.hub.join_live(sid, "000000", "x"), "E20")

    def test_e21_sections_carry_their_own_time_and_penalty(self):
        """E18: a section has its own minutes and wrong-answer penalty, marking uses it, and the result breaks down per section."""
        data = {"course_id": self.course["id"], "title": "Sections " + core.stamp(), "minutes": 30, "attempts_allowed": 1, "pass_pct": 50, "show_answers": "after_submit",
                "opens": core.stamp(core.now() - timedelta(hours=1)), "closes": core.stamp(core.now() + timedelta(days=1))}
        eid = int(self.hub.save_exam(self.owner, data)["id"])
        qs = [r["id"] for r in self.db.rows("SELECT id FROM questions WHERE course_id = ? AND kind IN ('single','truefalse','numeric') AND status = 'active' LIMIT 2", [self.course["id"]])]
        self.hub.exam_add_questions(self.owner, eid, qs)
        part = self.hub.save_section(self.owner, eid, {"title": "Part A", "minutes": 10, "negative_marking": 0.5})["sections"][0]
        self.hub.set_question_section(self.owner, eid, qs[0], part["id"])
        secs = self.hub.exam_detail(self.owner, eid)["sections"]
        self.assertEqual(len(secs), 1)
        self.assertEqual(secs[0]["questions"], 1)
        self.assertEqual(secs[0]["minutes"], 10)
        self.assertFalse(secs[0]["inherits_negative"])
        self.assertAlmostEqual(self.hub.penalty(eid, qs[0], 0.25), 0.5)
        self.assertAlmostEqual(self.hub.penalty(eid, qs[1], 0.25), 0.25)
        # a section can be removed and its questions stay in the exam
        self.hub.remove_section(self.owner, eid, part["id"])
        self.assertEqual(self.hub.exam_detail(self.owner, eid)["sections"], [])
        self.assertEqual(len(self.hub.exam_detail(self.owner, eid)["questions"]), 2)
        # the submitted result breaks the paper down by section
        part = self.hub.save_section(self.owner, eid, {"title": "Part A", "minutes": 10, "negative_marking": 0.5})["sections"][0]
        self.hub.set_question_section(self.owner, eid, qs[0], part["id"])
        self.hub.set_exam_status(self.owner, eid, "published")
        sid = self.fresh_student()
        att = self.hub.start_attempt(sid, eid)["attempt"]
        self.hub.submit_attempt(sid, att)
        out = self.hub.result(self.owner, att)
        self.assertEqual(len(out["sections"]), 1)
        self.assertEqual(out["sections"][0]["questions"], 1)
        self.assertGreater(out["sections"][0]["marks"], 0)
        self.assertEqual(out["sections"][0]["marked"], 1)
        self.assertEqual([q["section"] for q in out["questions"] if q["question_id"] == qs[0]], ["Part A"])

    def test_students_cannot_manage(self):
        self.rule(lambda: self.hub.bank(self.student))
        self.rule(lambda: self.hub.console(self.student))
        self.rule(lambda: self.hub.save_question(self.student, {"course_id": self.course["id"]}))

    def test_seed_is_rich(self):
        self.assertGreaterEqual(self.db.value("SELECT COUNT(*) FROM questions"), 150)
        self.assertGreaterEqual(self.db.value("SELECT COUNT(*) FROM attempts"), 1500)
        self.assertGreaterEqual(self.db.value("SELECT COUNT(*) FROM users WHERE role = 'student'"), 100)

    def test_dashboard_and_results(self):
        d = self.hub.dashboard()
        self.assertGreater(d["kpi"]["attempts"], 1000)
        eid = self.db.value("SELECT id FROM exams WHERE title LIKE '%Midterm' LIMIT 1")
        r = self.hub.exam_results(ADMIN, eid)
        self.assertEqual(len(r["bands"]), 5)
        self.assertGreater(r["stats"]["count"], 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
