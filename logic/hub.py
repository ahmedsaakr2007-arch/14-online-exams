"""ExamHallHub: one object that the web routes call. Business rules sit in the mixins and in core.py."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from data.database import Database
from logic import core
from logic.attempts import AttemptMixin
from logic.live import LiveMixin


class ExamHallHub(AttemptMixin, LiveMixin):
    def __init__(self, db: Database):
        self.db = db

    # ------------------------------------------------------------ identity and lookups
    def who(self) -> dict[str, Any]:
        users = self.db.rows("SELECT id, name, role, dept FROM users WHERE active = 1 ORDER BY CASE role WHEN 'admin' THEN 0 WHEN 'examiner' THEN 1 ELSE 2 END, id")
        return {"admins": [u for u in users if u["role"] == "admin"], "examiners": [u for u in users if u["role"] == "examiner"], "students": [u for u in users if u["role"] == "student"][:40]}

    def lookups(self) -> dict[str, Any]:
        return {"kinds": core.KINDS, "difficulty": core.DIFFICULTY, "flag_kinds": core.FLAG_KINDS, "show_modes": core.SHOW_MODES, "tags": [r["name"] for r in self.db.rows("SELECT name FROM tags ORDER BY name")],
                "courses": self.db.rows("SELECT c.id, c.code, c.title, c.color, c.examiner_id, u.name AS examiner FROM courses c JOIN users u ON u.id = c.examiner_id WHERE c.active = 1 ORDER BY c.code"),
                "settings": {k: self.setting(k) for k in ("app_name", "institution", "default_minutes", "default_pass")}, "now": core.stamp()}

    def search(self, uid: int, q: str) -> dict[str, Any]:
        like = f"%{q.strip()}%"
        exams = self.db.rows("SELECT e.id, e.title, c.code FROM exams e JOIN courses c ON c.id = e.course_id WHERE e.title LIKE ? AND e.status <> 'draft' LIMIT 8", [like])
        qs = self.db.rows("SELECT q.id, q.prompt, c.code FROM questions q JOIN courses c ON c.id = q.course_id WHERE q.prompt LIKE ? LIMIT 8", [like]) if self.is_examiner(uid) else []
        return {"exams": exams, "questions": qs}

    def notifications(self, uid: int) -> list[dict[str, Any]]:
        return self.db.rows("SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 60", [uid])

    def read_notifications(self, uid: int) -> dict[str, Any]:
        self.db.run("UPDATE notifications SET read = 1 WHERE user_id = ?", [uid])
        return {"ok": True}

    def courses_for(self, uid: int) -> list[dict[str, Any]]:
        if self.role(uid) == "student":
            rows = self.db.rows("SELECT c.* FROM courses c JOIN enrollments en ON en.course_id = c.id WHERE en.student_id = ? ORDER BY c.code", [uid])
        elif self.is_admin(uid):
            rows = self.db.rows("SELECT * FROM courses ORDER BY code")
        else:
            rows = self.db.rows("SELECT * FROM courses WHERE examiner_id = ? ORDER BY code", [uid])
        for c in rows:
            c["students"] = int(self.db.value("SELECT COUNT(*) FROM enrollments WHERE course_id = ?", [c["id"]]))
            c["exams"] = int(self.db.value("SELECT COUNT(*) FROM exams WHERE course_id = ? AND status <> 'draft'", [c["id"]]))
            c["questions"] = int(self.db.value("SELECT COUNT(*) FROM questions WHERE course_id = ? AND status = 'active'", [c["id"]]))
            c["announcements"] = self.db.rows("SELECT a.title, a.body, a.created FROM announcements a WHERE a.course_id = ? ORDER BY a.id DESC LIMIT 3", [c["id"]])
        return rows

    def post_announcement(self, uid: int, course_id: int, title: str, body: str) -> dict[str, Any]:
        self.need(self.is_examiner(uid) and self.can_manage(uid, course_id), "Only the course examiner posts announcements.")
        self.need(len(title.strip()) >= 3 and len(body.strip()) >= 3, "Write a title and a message.")
        self.db.insert("announcements", {"course_id": course_id, "author_id": uid, "title": title.strip(), "body": body.strip()[:500], "created": core.stamp()})
        for s in self.db.rows("SELECT student_id FROM enrollments WHERE course_id = ?", [course_id]):
            self.notify(s["student_id"], title.strip(), body.strip()[:80], "s/home")
        return {"ok": True}

    # ------------------------------------------------------------ student home
    def student_home(self, uid: int) -> dict[str, Any]:
        exams = self.my_exam_list(uid)
        results = self.my_results(uid)
        graded = [r for r in results if r["pct"] is not None]
        open_now = [e for e in exams if e["phase"] == "open" and (e["used"] < e["allowed"] or e["open_attempt"])]
        upcoming = sorted([e for e in exams if e["phase"] == "upcoming"], key=lambda e: e["opens"])
        return {"open": open_now, "upcoming": upcoming[:5], "results": results[:6], "courses": self.courses_for(uid),
                "kpi": {"avg": round(sum(r["pct"] for r in graded) / len(graded), 1) if graded else 0, "passed": sum(1 for r in graded if r["passed"]), "taken": len(graded),
                        "streak": sum(1 for r in graded[:5] if r["passed"]), "waiting": sum(1 for r in results if r["status"] == "submitted")},
                "trend": [{"label": r["code"], "value": r["pct"]} for r in reversed(graded[:8])], "live": [s for s in self.live_list(uid) if s["status"] != "finished"],
                "unread": int(self.db.value("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND read = 0", [uid]))}

    # ------------------------------------------------------------ examiner console
    def console(self, uid: int) -> dict[str, Any]:
        self.need(self.is_examiner(uid), "Only examiners open the console.")
        exams = self.my_exams(uid)
        return {"exams": exams[:12], "queue": len(self.marking_queue(uid)), "regrades": sum(1 for r in self.regrade_list(uid) if r["status"] == "open"),
                "flags": len(self.flag_queue(uid)), "live": [s for s in self.live_list(uid) if s["status"] != "finished"][:5],
                "kpi": {"running": sum(1 for e in exams if e["phase"] == "open"), "upcoming": sum(1 for e in exams if e["phase"] == "upcoming"), "drafts": sum(1 for e in exams if e["phase"] == "draft"),
                        "questions": int(self.db.value("SELECT COUNT(*) FROM questions q JOIN courses c ON c.id = q.course_id WHERE q.status = 'active'" + ("" if self.is_admin(uid) else " AND c.examiner_id = " + str(int(uid)))))},
                "inprogress": self.db.rows("SELECT a.id, u.name AS student, e.title, a.deadline, a.flags FROM attempts a JOIN users u ON u.id = a.student_id JOIN exams e ON e.id = a.exam_id JOIN courses c ON c.id = e.course_id WHERE a.status = 'in_progress'" + ("" if self.is_admin(uid) else " AND c.examiner_id = " + str(int(uid))) + " ORDER BY a.deadline LIMIT 12")}

    def exam_results(self, uid: int, eid: int) -> dict[str, Any]:
        e = self.exam_summary(eid)
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        attempts = self.db.rows("SELECT a.id, a.number, a.status, a.score, a.max_score, a.pct, a.passed, a.flags, a.submitted, a.auto_submitted, u.name AS student FROM attempts a JOIN users u ON u.id = a.student_id WHERE a.exam_id = ? ORDER BY a.pct DESC", [eid])
        for a in attempts:
            a["letter"] = core.letter(a["pct"] or 0)
        bands = {b: 0 for _, b in core.GRADE_BANDS}
        for a in attempts:
            if a["pct"] is not None:
                bands[a["letter"]] += 1
        items = []
        for r in self.db.rows("SELECT aq.question_id, q.prompt, q.kind, q.difficulty, COUNT(*) AS n, AVG(CASE WHEN an.score IS NULL THEN NULL ELSE an.score / aq.points END) AS ratio FROM attempt_questions aq JOIN attempts t ON t.id = aq.attempt_id JOIN questions q ON q.id = aq.question_id LEFT JOIN answers an ON an.attempt_id = aq.attempt_id AND an.question_id = aq.question_id WHERE t.exam_id = ? AND t.status IN ('submitted','graded') GROUP BY aq.question_id ORDER BY ratio", [eid]):
            items.append({"question_id": r["question_id"], "prompt": r["prompt"], "kind": r["kind"], "difficulty": r["difficulty"], "n": r["n"], "correct_pct": round(100 * (r["ratio"] or 0), 1)})
        pcts = [a["pct"] for a in attempts if a["pct"] is not None]
        stats = {"count": len(pcts), "avg": round(sum(pcts) / len(pcts), 1) if pcts else 0, "high": max(pcts) if pcts else 0, "low": min(pcts) if pcts else 0,
                 "pass_rate": round(100 * sum(1 for a in attempts if a["passed"]) / len(pcts), 1) if pcts else 0}
        return {"exam": e, "attempts": attempts, "bands": [{"label": k, "value": v} for k, v in bands.items()], "items": items, "stats": stats}

    # ------------------------------------------------------------ proctoring
    def flag_queue(self, uid: int) -> list[dict[str, Any]]:
        self.need(self.is_examiner(uid), "Only examiners review flags.")
        sql = ("SELECT t.id AS attempt_id, u.name AS student, e.title AS exam, c.code, t.status, t.flags, MAX(f.at) AS last_at, GROUP_CONCAT(DISTINCT f.kind) AS kinds FROM proctor_flags f JOIN attempts t ON t.id = f.attempt_id JOIN users u ON u.id = t.student_id "
               "JOIN exams e ON e.id = t.exam_id JOIN courses c ON c.id = e.course_id WHERE f.status = 'open'")
        args: list[Any] = []
        if not self.is_admin(uid):
            sql += " AND c.examiner_id = ?"
            args.append(uid)
        return self.db.rows(sql + " GROUP BY t.id ORDER BY t.flags DESC LIMIT 60", args)

    def review_flags(self, uid: int, aid: int, verdict: str) -> dict[str, Any]:
        att = self.db.row("SELECT * FROM attempts WHERE id = ?", [aid])
        self.need(att is not None, "Attempt not found.")
        assert att is not None
        e = self.exam(att["exam_id"])
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        self.need(verdict in ("cleared", "confirmed"), "Choose cleared or confirmed.")
        self.db.run("UPDATE proctor_flags SET status = ?, reviewed_by = ? WHERE attempt_id = ? AND status = 'open'", [verdict, uid, aid])
        if verdict == "confirmed" and att["status"] != "in_progress":
            self.db.update("attempts", aid, {"status": "void", "passed": 0})
            self.notify(att["student_id"], f"Attempt voided: {e['title']}", "Proctor flags were confirmed.", f"s/result/{aid}")
        self.db.update("attempts", aid, {"flags": int(self.db.value("SELECT COUNT(*) FROM proctor_flags WHERE attempt_id = ? AND status = 'open'", [aid]))})
        self.log(uid, "flags." + verdict, f"A{aid}")
        return {"ok": True}

    # ------------------------------------------------------------ admin
    def _days(self, n: int) -> list[str]:
        d = core.now().date()
        return [(d - timedelta(days=n - 1 - i)).isoformat() for i in range(n)]

    def dashboard(self) -> dict[str, Any]:
        days = self._days(14)
        counts = {r["d"]: r["n"] for r in self.db.rows("SELECT substr(submitted, 1, 10) AS d, COUNT(*) AS n FROM attempts WHERE submitted >= ? GROUP BY d", [days[0]])}
        return {"kpi": {"students": int(self.db.value("SELECT COUNT(*) FROM users WHERE role = 'student' AND active = 1")), "examiners": int(self.db.value("SELECT COUNT(*) FROM users WHERE role = 'examiner'")),
                        "courses": int(self.db.value("SELECT COUNT(*) FROM courses")), "exams": int(self.db.value("SELECT COUNT(*) FROM exams WHERE status <> 'draft'")),
                        "attempts": int(self.db.value("SELECT COUNT(*) FROM attempts WHERE status <> 'in_progress'")), "questions": int(self.db.value("SELECT COUNT(*) FROM questions WHERE status = 'active'")),
                        "avg": round(float(self.db.value("SELECT AVG(pct) FROM attempts WHERE pct IS NOT NULL", [], 0)), 1), "pass_rate": round(100 * float(self.db.value("SELECT AVG(passed) FROM attempts WHERE passed IS NOT NULL", [], 0)), 1),
                        "open_flags": int(self.db.value("SELECT COUNT(*) FROM proctor_flags WHERE status = 'open'")), "voided": int(self.db.value("SELECT COUNT(*) FROM attempts WHERE status = 'void'"))},
                "trend": {"days": days, "attempts": [counts.get(d, 0) for d in days]},
                "by_course": self.db.rows("SELECT c.code AS name, COUNT(a.id) AS n, ROUND(AVG(a.pct), 1) AS avg FROM courses c LEFT JOIN exams e ON e.course_id = c.id LEFT JOIN attempts a ON a.exam_id = e.id AND a.pct IS NOT NULL GROUP BY c.id ORDER BY n DESC LIMIT 10"),
                "by_kind": self.db.rows("SELECT kind AS name, COUNT(*) AS n FROM questions GROUP BY kind ORDER BY n DESC"),
                "hardest": self.db.rows("SELECT q.prompt AS name, ROUND(100 * AVG(an.score / aq.points), 0) AS pct FROM answers an JOIN attempt_questions aq ON aq.attempt_id = an.attempt_id AND aq.question_id = an.question_id JOIN questions q ON q.id = an.question_id WHERE an.score IS NOT NULL GROUP BY q.id HAVING COUNT(*) >= 8 ORDER BY pct LIMIT 6")}

    def reports(self) -> dict[str, Any]:
        return {"grades": [{"name": b, "n": int(self.db.value("SELECT COUNT(*) FROM attempts WHERE pct IS NOT NULL AND pct >= ? AND pct < ?", [lo, hi]))} for lo, hi, b in ((90, 101, "A"), (80, 90, "B"), (70, 80, "C"), (60, 70, "D"), (0, 60, "F"))],
                "flag_kinds": self.db.rows("SELECT kind AS name, COUNT(*) AS n FROM proctor_flags GROUP BY kind ORDER BY n DESC"),
                "difficulty": self.db.rows("SELECT difficulty AS name, COUNT(*) AS n FROM questions GROUP BY difficulty"),
                "examiners": self.db.rows("SELECT u.name AS name, COUNT(e.id) AS n FROM users u LEFT JOIN courses c ON c.examiner_id = u.id LEFT JOIN exams e ON e.course_id = c.id WHERE u.role = 'examiner' GROUP BY u.id ORDER BY n DESC"),
                "auto_submitted": int(self.db.value("SELECT COUNT(*) FROM attempts WHERE auto_submitted = 1")), "certificates": int(self.db.value("SELECT COUNT(*) FROM certificates")),
                "accommodations": int(self.db.value("SELECT COUNT(*) FROM accommodations")), "regrades": self.db.rows("SELECT status AS name, COUNT(*) AS n FROM regrades GROUP BY status"),
                "top": self.db.rows("SELECT u.name, ROUND(AVG(a.pct), 1) AS avg, COUNT(*) AS n FROM attempts a JOIN users u ON u.id = a.student_id WHERE a.pct IS NOT NULL GROUP BY u.id HAVING n >= 3 ORDER BY avg DESC LIMIT 8")}

    def people(self, text: str = "") -> list[dict[str, Any]]:
        like = f"%{text}%"
        return self.db.rows("SELECT u.id, u.name, u.email, u.role, u.dept, u.active, u.extra_time_pct, (SELECT COUNT(*) FROM enrollments WHERE student_id = u.id) AS courses, (SELECT COUNT(*) FROM attempts WHERE student_id = u.id AND status <> 'in_progress') AS attempts FROM users u WHERE u.name LIKE ? OR u.email LIKE ? ORDER BY u.role, u.name", [like, like])

    def set_user(self, actor: int, uid: int, field: str, value: Any) -> dict[str, Any]:
        self.need(self.is_admin(actor), "Only an admin can change an account.")
        self.need(field in ("active", "role", "extra_time_pct"), "Unknown field.")
        if field == "role":
            self.need(value in ("student", "examiner", "admin"), "Unknown role.")
            self.need(not (uid == actor and value != "admin"), "You cannot remove your own admin role.")
        if field == "extra_time_pct":
            self.need(0 <= int(value) <= 100, "Extra time is 0 to 100 percent.", "E12")
            value = int(value)
        if field == "active":
            self.need(not (uid == actor and not value), "You cannot deactivate yourself.")
            value = 1 if value else 0
        self.db.update("users", uid, {field: value})
        self.log(actor, "user." + field, f"U{uid}", str(value))
        return {"ok": True}

    def save_settings(self, actor: int, values: dict[str, Any]) -> dict[str, Any]:
        self.need(self.is_admin(actor), "Only an admin can change settings.")
        for k in ("app_name", "institution", "default_minutes", "default_pass"):
            if k in values:
                v = str(values[k]).strip()
                if k == "default_minutes":
                    self.need(v.isdigit() and 5 <= int(v) <= 300, "The default time is 5 to 300 minutes.")
                if k == "default_pass":
                    self.need(v.isdigit() and 0 <= int(v) <= 100, "The default pass mark is 0 to 100.")
                self.db.run("INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", [k, v])
        self.log(actor, "settings.save")
        return self.lookups()["settings"]

    def activity(self) -> list[dict[str, Any]]:
        return self.db.rows("SELECT a.*, u.name AS actor FROM activity_log a LEFT JOIN users u ON u.id = a.actor_id ORDER BY a.id DESC LIMIT 200")

    def roster(self, uid: int, course_id: int) -> list[dict[str, Any]]:
        self.need(self.is_examiner(uid) and self.can_manage(uid, course_id), "This is not your course.")
        return self.db.rows("SELECT u.id, u.name, u.email, u.extra_time_pct, (SELECT ROUND(AVG(a.pct), 1) FROM attempts a JOIN exams e ON e.id = a.exam_id WHERE a.student_id = u.id AND e.course_id = ? AND a.pct IS NOT NULL) AS avg, (SELECT COUNT(*) FROM attempts a JOIN exams e ON e.id = a.exam_id WHERE a.student_id = u.id AND e.course_id = ? AND a.status <> 'in_progress') AS attempts FROM users u JOIN enrollments en ON en.student_id = u.id WHERE en.course_id = ? ORDER BY u.name", [course_id, course_id, course_id])
