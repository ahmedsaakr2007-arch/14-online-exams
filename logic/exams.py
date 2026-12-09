"""Question bank and exam builder (examiner side)."""

from __future__ import annotations

from typing import Any

from logic import core
from logic.base import BaseMixin


class ExamMixin(BaseMixin):
    # ------------------------------------------------------------ question bank
    def question_card(self, q: dict[str, Any], with_answers: bool = True) -> dict[str, Any]:
        q = dict(q)
        q["options"] = self.db.rows("SELECT id, pos, text, correct FROM options WHERE question_id = ? ORDER BY pos", [q["id"]])
        if not with_answers:
            for o in q["options"]:
                o.pop("correct", None)
            for k in ("numeric_answer", "numeric_tol", "short_answers", "explanation"):
                q.pop(k, None)
        q["tags"] = [r["name"] for r in self.db.rows("SELECT t.name FROM question_tags qt JOIN tags t ON t.id = qt.tag_id WHERE qt.question_id = ? ORDER BY t.name", [q["id"]])]
        return q

    def bank(self, uid: int, course_id: int = 0, kind: str = "", difficulty: str = "", tag: str = "", text: str = "") -> list[dict[str, Any]]:
        self.need(self.is_examiner(uid), "Only examiners open the question bank.")
        sql = "SELECT q.*, c.code AS course_code FROM questions q JOIN courses c ON c.id = q.course_id WHERE 1 = 1"
        args: list[Any] = []
        if not self.is_admin(uid):
            sql += " AND c.examiner_id = ?"
            args.append(uid)
        for col, val in (("q.course_id", course_id), ("q.kind", kind), ("q.difficulty", difficulty)):
            if val:
                sql += f" AND {col} = ?"
                args.append(val)
        if text:
            sql += " AND q.prompt LIKE ?"
            args.append(f"%{text}%")
        if tag:
            sql += " AND q.id IN (SELECT qt.question_id FROM question_tags qt JOIN tags t ON t.id = qt.tag_id WHERE t.name = ?)"
            args.append(tag)
        rows = self.db.rows(sql + " ORDER BY q.id DESC LIMIT 300", args)
        return [self.question_card(r) for r in rows]

    def save_question(self, uid: int, data: dict[str, Any]) -> dict[str, Any]:
        self.need(self.is_examiner(uid), "Only examiners write questions.")
        course_id = int(data.get("course_id") or 0)
        self.need(self.can_manage(uid, course_id), "You can only add questions to your own courses.")
        kind = str(data.get("kind", ""))
        self.need(kind in core.KINDS, "Choose a question type.")
        prompt = str(data.get("prompt", "")).strip()
        self.need(len(prompt) >= 6, "Write the question (at least 6 characters).")
        points = float(data.get("points") or 1)
        self.need(0 < points <= 100, "Points are above 0 and at most 100.")
        diff = str(data.get("difficulty") or "medium")
        self.need(diff in core.DIFFICULTY, "Unknown difficulty.")
        opts = [o for o in data.get("options", []) if str(o.get("text", "")).strip()]
        if kind in ("single", "multi"):
            self.need(len(opts) >= 2, "A choice question needs at least 2 options.")
            n_ok = sum(1 for o in opts if o.get("correct"))
            self.need(n_ok >= 1, "Mark at least one correct option.")
            self.need(kind == "multi" or n_ok == 1, "A single choice question has exactly one correct option.")
        if kind == "truefalse":
            opts = [{"text": "True", "correct": bool(data.get("tf_true", True))}, {"text": "False", "correct": not bool(data.get("tf_true", True))}]
        if kind == "numeric":
            self.need(data.get("numeric_answer") not in (None, ""), "Give the numeric answer.")
        if kind == "short":
            self.need(bool(core.split(str(data.get("short_answers", "")))), "Give at least one accepted answer.")
        values = {"course_id": course_id, "kind": kind, "prompt": prompt, "explanation": str(data.get("explanation", ""))[:600], "points": points, "difficulty": diff,
                  "numeric_answer": float(data["numeric_answer"]) if kind == "numeric" else None, "numeric_tol": float(data.get("numeric_tol") or 0),
                  "short_answers": "|".join(core.split(str(data.get("short_answers", "")))) if kind == "short" else ""}
        qid = int(data.get("id") or 0)
        if qid:
            old = self.db.row("SELECT * FROM questions WHERE id = ?", [qid])
            self.need(old is not None and self.can_manage(uid, old["course_id"]), "Question not found.")
            self.need(not self.db.value("SELECT 1 FROM exam_questions eq JOIN exams e ON e.id = eq.exam_id WHERE eq.question_id = ? AND e.status <> 'draft'", [qid], 0),
                      "This question is in a published exam. Retire it and write a new one.", "E16")
            self.db.update("questions", qid, values)
            self.db.run("DELETE FROM options WHERE question_id = ?", [qid])
            self.db.run("DELETE FROM question_tags WHERE question_id = ?", [qid])
        else:
            qid = self.db.insert("questions", {**values, "author_id": uid, "created": core.stamp(), "status": "active", "used": 0})
        for i, o in enumerate(opts):
            self.db.insert("options", {"question_id": qid, "pos": i + 1, "text": str(o["text"]).strip(), "correct": 1 if o.get("correct") else 0})
        for name in core.split(",".join(data.get("tags", []))):
            tid = self.db.value("SELECT id FROM tags WHERE name = ?", [name], 0) or self.db.insert("tags", {"name": name})
            self.db.run("INSERT OR IGNORE INTO question_tags (question_id, tag_id) VALUES (?, ?)", [qid, tid])
        if kind == "essay":
            self.db.run("DELETE FROM rubrics WHERE question_id = ?", [qid])
            for r in data.get("rubric", []):
                if str(r.get("criterion", "")).strip() and float(r.get("max_points") or 0) > 0:
                    self.db.insert("rubrics", {"question_id": qid, "criterion": str(r["criterion"]).strip(), "max_points": float(r["max_points"])})
        self.log(uid, "question.save", f"Q{qid}", kind)
        return self.question_card(self.db.row("SELECT * FROM questions WHERE id = ?", [qid]) or {})

    def retire_question(self, uid: int, qid: int) -> dict[str, Any]:
        q = self.db.row("SELECT * FROM questions WHERE id = ?", [qid])
        self.need(q is not None and self.can_manage(uid, q["course_id"]), "Question not found.")
        assert q is not None
        in_published = self.db.value("SELECT 1 FROM exam_questions eq JOIN exams e ON e.id = eq.exam_id WHERE eq.question_id = ? AND e.status <> 'draft'", [qid], 0)
        if in_published:
            self.db.update("questions", qid, {"status": "retired"})       # E16: only retire
        else:
            self.db.run("DELETE FROM exam_questions WHERE question_id = ?", [qid])
            self.db.run("DELETE FROM options WHERE question_id = ?", [qid])
            self.db.run("DELETE FROM question_tags WHERE question_id = ?", [qid])
            self.db.run("DELETE FROM rubrics WHERE question_id = ?", [qid])
            self.db.run("DELETE FROM questions WHERE id = ?", [qid])
        self.log(uid, "question.retire", f"Q{qid}")
        return {"retired": bool(in_published), "deleted": not in_published}

    # ------------------------------------------------------------ exams
    def my_exams(self, uid: int) -> list[dict[str, Any]]:
        self.need(self.is_examiner(uid), "Only examiners manage exams.")
        sql = "SELECT e.id FROM exams e JOIN courses c ON c.id = e.course_id"
        args: list[Any] = []
        if not self.is_admin(uid):
            sql += " WHERE c.examiner_id = ?"
            args.append(uid)
        return [self.exam_summary(r["id"]) for r in self.db.rows(sql + " ORDER BY e.opens DESC", args)]

    def exam_summary(self, eid: int) -> dict[str, Any]:
        e = self.exam(eid)
        e["question_count"] = int(self.db.value("SELECT COUNT(*) FROM exam_questions WHERE exam_id = ?", [eid]) + self.db.value("SELECT COALESCE(SUM(picks), 0) FROM exam_pools WHERE exam_id = ?", [eid]))
        e["total_points"] = round(float(self.db.value("SELECT COALESCE(SUM(points), 0) FROM exam_questions WHERE exam_id = ?", [eid]) + self.db.value("SELECT COALESCE(SUM(picks * points), 0) FROM exam_pools WHERE exam_id = ?", [eid])), 2)
        e["attempts"] = int(self.db.value("SELECT COUNT(*) FROM attempts WHERE exam_id = ? AND status <> 'in_progress'", [eid]))
        e["enrolled"] = int(self.db.value("SELECT COUNT(*) FROM enrollments WHERE course_id = ?", [e["course_id"]]))
        e["avg_pct"] = round(float(self.db.value("SELECT AVG(pct) FROM attempts WHERE exam_id = ? AND pct IS NOT NULL", [eid], 0)), 1)
        e["needs_marking"] = int(self.db.value("SELECT COUNT(*) FROM answers a JOIN attempts t ON t.id = a.attempt_id JOIN questions q ON q.id = a.question_id WHERE t.exam_id = ? AND q.kind = 'essay' AND a.score IS NULL AND t.status = 'submitted'", [eid]))
        e["phase"] = self.phase(e)
        return e

    def phase(self, e: dict[str, Any]) -> str:
        if e["status"] == "draft":
            return "draft"
        n = core.now()
        if e["status"] == "closed" or n > core.parse(e["closes"]):
            return "closed"
        return "open" if n >= core.parse(e["opens"]) else "upcoming"

    def exam_detail(self, uid: int, eid: int) -> dict[str, Any]:
        e = self.exam_summary(eid)
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        e["questions"] = []
        for r in self.db.rows("SELECT eq.id AS link, eq.pos, eq.points AS exam_points, eq.section_id, q.* FROM exam_questions eq JOIN questions q ON q.id = eq.question_id WHERE eq.exam_id = ? ORDER BY eq.pos", [eid]):
            card = self.question_card(r)
            card["section_id"] = r["section_id"]
            e["questions"].append(card)
        e["sections"] = self.sections(eid)
        e["pools"] = self.db.rows("SELECT p.*, t.name AS tag FROM exam_pools p JOIN tags t ON t.id = p.tag_id WHERE p.exam_id = ?", [eid])
        e["accommodations"] = self.db.rows("SELECT a.*, u.name FROM accommodations a JOIN users u ON u.id = a.student_id WHERE a.exam_id = ?", [eid])
        return e

    def save_exam(self, uid: int, data: dict[str, Any]) -> dict[str, Any]:
        course_id = int(data.get("course_id") or 0)
        self.need(self.can_manage(uid, course_id), "You can only create exams in your own courses.")
        title = str(data.get("title", "")).strip()
        self.need(len(title) >= 4, "Give the exam a title (at least 4 characters).")
        minutes = int(data.get("minutes") or 0)
        self.need(5 <= minutes <= 300, "The time limit is 5 to 300 minutes.")
        attempts = int(data.get("attempts_allowed") or 1)
        self.need(1 <= attempts <= 5, "Attempts are 1 to 5.")
        pass_pct = float(data["pass_pct"] if data.get("pass_pct") not in (None, "") else 50)
        self.need(0 <= pass_pct <= 100, "The pass mark is 0 to 100 percent.")
        neg = float(data.get("negative_marking") or 0)
        self.need(neg in (0, 0.25, 0.33, 0.5), "Negative marking is 0, 0.25, 0.33 or 0.5.")
        show = str(data.get("show_answers") or "after_close")
        self.need(show in core.SHOW_MODES, "Unknown answer review mode.")
        opens, closes = str(data.get("opens", "")), str(data.get("closes", ""))
        self.need(bool(opens) and bool(closes), "Set when the exam opens and closes.")
        self.need(core.parse(opens) < core.parse(closes), "The exam must open before it closes.", "E17")
        values = {"course_id": course_id, "title": title, "description": str(data.get("description", ""))[:500], "opens": opens.replace("T", " ") + (":00" if len(opens) <= 16 else ""),
                  "closes": closes.replace("T", " ") + (":00" if len(closes) <= 16 else ""), "minutes": minutes, "attempts_allowed": attempts, "pass_pct": pass_pct,
                  "shuffle_questions": 1 if data.get("shuffle_questions", True) else 0, "shuffle_options": 1 if data.get("shuffle_options", True) else 0,
                  "negative_marking": neg, "one_at_a_time": 1 if data.get("one_at_a_time", True) else 0, "show_answers": show, "access_code": str(data.get("access_code", "")).strip()}
        eid = int(data.get("id") or 0)
        if eid:
            old = self.exam(eid)
            self.need(self.can_manage(uid, old["course_id"]), "This is not your exam.")
            self.need(old["status"] == "draft" or not self.db.value("SELECT 1 FROM attempts WHERE exam_id = ?", [eid], 0), "Students already started this exam. Settings are locked.", "E16")
            self.db.update("exams", eid, values)
        else:
            eid = self.db.insert("exams", {**values, "status": "draft", "created_by": uid, "created": core.stamp()})
        self.log(uid, "exam.save", f"EX{eid}", title)
        return self.exam_summary(eid)

    def sections(self, eid: int) -> list[dict[str, Any]]:
        """E18: the sections of an exam, each with its own time and wrong-answer penalty, and the marks it carries."""
        rows = self.db.rows("SELECT s.*, COUNT(eq.id) AS questions, COALESCE(SUM(eq.points), 0) AS marks FROM exam_sections s "
                            "LEFT JOIN exam_questions eq ON eq.section_id = s.id WHERE s.exam_id = ? GROUP BY s.id ORDER BY s.pos", [eid])
        for r in rows:
            r["negative"] = r["negative_marking"]
            r["inherits_negative"] = r["negative_marking"] < 0
        return rows

    def save_section(self, uid: int, eid: int, data: dict[str, Any]) -> dict[str, Any]:
        """E18: create or edit a section."""
        e = self.exam(eid)
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        self.need(e["status"] == "draft" or not self.db.value("SELECT 1 FROM attempts WHERE exam_id = ?", [eid], 0), "Students already started this exam. Sections are locked.", "E16")
        title = str(data.get("title", "")).strip()
        self.need(len(title) >= 2, "Give the section a title.", "E18")
        minutes = int(data.get("minutes") or 0)
        self.need(0 <= minutes <= 300, "A section's time is 0 to 300 minutes, 0 for no time of its own.", "E18")
        neg = float(data.get("negative_marking") if data.get("negative_marking") not in (None, "") else -1)
        self.need(neg in (-1, 0, 0.25, 0.33, 0.5), "A section's wrong-answer penalty is inherit, 0, 0.25, 0.33 or 0.5.", "E18")
        sid = int(data.get("id") or 0)
        values = {"title": title, "minutes": minutes, "negative_marking": neg}
        if sid:
            row = self.db.row("SELECT * FROM exam_sections WHERE id = ? AND exam_id = ?", [sid, eid])
            self.need(row is not None, "That section is not part of this exam.", "E18")
            self.db.update("exam_sections", sid, values)
        else:
            pos = int(self.db.value("SELECT COALESCE(MAX(pos), 0) FROM exam_sections WHERE exam_id = ?", [eid])) + 1
            sid = self.db.insert("exam_sections", {**values, "exam_id": eid, "pos": pos})
        self.log(uid, "exam.section", f"EX{eid}", title)
        return {"sections": self.sections(eid)}

    def remove_section(self, uid: int, eid: int, sid: int) -> dict[str, Any]:
        """E18: remove a section; its questions stay in the exam with no section."""
        e = self.exam(eid)
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        self.need(e["status"] == "draft", "A published exam cannot lose a section.", "E16")
        self.db.run("UPDATE exam_questions SET section_id = NULL WHERE exam_id = ? AND section_id = ?", [eid, sid])
        self.db.run("DELETE FROM exam_sections WHERE id = ? AND exam_id = ?", [sid, eid])
        return {"sections": self.sections(eid)}

    def set_question_section(self, uid: int, eid: int, qid: int, sid: int) -> dict[str, Any]:
        """E18: move one exam question into a section, or out of every section with 0."""
        e = self.exam(eid)
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        self.need(e["status"] == "draft", "Questions can only move while the exam is a draft.", "E16")
        if sid:
            self.need(self.db.value("SELECT 1 FROM exam_sections WHERE id = ? AND exam_id = ?", [sid, eid], 0), "That section is not part of this exam.", "E18")
        self.db.run("UPDATE exam_questions SET section_id = ? WHERE exam_id = ? AND question_id = ?", [sid or None, eid, qid])
        return {"sections": self.sections(eid)}

    def exam_add_questions(self, uid: int, eid: int, ids: list[int], points: float = 0) -> dict[str, Any]:
        e = self.exam(eid)
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        self.need(e["status"] == "draft", "Questions can only change while the exam is a draft.", "E16")
        pos = int(self.db.value("SELECT COALESCE(MAX(pos), 0) FROM exam_questions WHERE exam_id = ?", [eid]))
        for qid in ids:
            q = self.db.row("SELECT * FROM questions WHERE id = ? AND status = 'active'", [qid])
            if q is None or q["course_id"] != e["course_id"]:
                continue
            if self.db.value("SELECT 1 FROM exam_questions WHERE exam_id = ? AND question_id = ?", [eid, qid], 0):
                continue
            pos += 1
            sec = self.db.value("SELECT id FROM exam_sections WHERE exam_id = ? ORDER BY pos LIMIT 1", [eid], 0) or None
            self.db.insert("exam_questions", {"exam_id": eid, "question_id": qid, "pos": pos, "points": points or q["points"], "section_id": sec})
            self.db.run("UPDATE questions SET used = used + 1 WHERE id = ?", [qid])
        return self.exam_detail(uid, eid)

    def exam_remove_question(self, uid: int, eid: int, qid: int) -> dict[str, Any]:
        e = self.exam(eid)
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        self.need(e["status"] == "draft", "A published exam cannot lose questions.", "E16")
        self.db.run("DELETE FROM exam_questions WHERE exam_id = ? AND question_id = ?", [eid, qid])
        return self.exam_detail(uid, eid)

    def exam_add_pool(self, uid: int, eid: int, tag: str, difficulty: str, picks: int, points: float) -> dict[str, Any]:
        e = self.exam(eid)
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        self.need(e["status"] == "draft", "Pools can only change while the exam is a draft.", "E16")
        tid = self.db.value("SELECT id FROM tags WHERE name = ?", [tag.strip().lower()], 0)
        self.need(bool(tid), "Unknown tag.")
        self.need(1 <= picks <= 30 and points > 0, "Pick 1 to 30 questions worth more than 0 points.")
        avail = self.pool_candidates(e["course_id"], int(tid), difficulty, eid)
        self.need(len(avail) >= picks, f"Only {len(avail)} matching questions in the bank.", "E6")
        self.db.insert("exam_pools", {"exam_id": eid, "tag_id": tid, "difficulty": difficulty, "picks": picks, "points": points})
        return self.exam_detail(uid, eid)

    def pool_candidates(self, course_id: int, tag_id: int, difficulty: str, eid: int) -> list[int]:
        sql = "SELECT q.id FROM questions q JOIN question_tags qt ON qt.question_id = q.id WHERE q.course_id = ? AND qt.tag_id = ? AND q.status = 'active' AND q.kind <> 'essay'"
        args: list[Any] = [course_id, tag_id]
        if difficulty:
            sql += " AND q.difficulty = ?"
            args.append(difficulty)
        sql += " AND q.id NOT IN (SELECT question_id FROM exam_questions WHERE exam_id = ?)"
        args.append(eid)
        return [r["id"] for r in self.db.rows(sql, args)]

    def exam_remove_pool(self, uid: int, eid: int, pid: int) -> dict[str, Any]:
        e = self.exam(eid)
        self.need(self.can_manage(uid, e["course_id"]) and e["status"] == "draft", "Pools can only change while the exam is a draft.", "E16")
        self.db.run("DELETE FROM exam_pools WHERE id = ? AND exam_id = ?", [pid, eid])
        return self.exam_detail(uid, eid)

    def set_exam_status(self, uid: int, eid: int, status: str) -> dict[str, Any]:
        e = self.exam_summary(eid)
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        self.need(status in ("draft", "published", "closed"), "Unknown status.")
        if status == "published":
            self.need(e["question_count"] >= 1, "Add at least one question or pool before publishing.", "E17")
            self.need(e["total_points"] > 0, "The exam needs points above 0.", "E17")
            self.need(core.parse(e["opens"]) < core.parse(e["closes"]), "The exam must open before it closes.", "E17")
            if e["status"] == "draft":
                for s in self.db.rows("SELECT student_id FROM enrollments WHERE course_id = ?", [e["course_id"]]):
                    self.notify(s["student_id"], f"New exam: {e['title']}", f"{e['course_code']} opens {e['opens'][:16]}", f"s/exam/{eid}")
        if status == "draft":
            self.need(not self.db.value("SELECT 1 FROM attempts WHERE exam_id = ?", [eid], 0), "Students already started this exam.", "E16")
        self.db.update("exams", eid, {"status": status})
        self.log(uid, "exam." + status, f"EX{eid}", e["title"])
        return self.exam_summary(eid)

    def set_accommodation(self, uid: int, eid: int, student_id: int, extra_pct: int, extra_attempts: int, note: str) -> dict[str, Any]:
        e = self.exam(eid)
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        self.need(self.enrolled(student_id, e["course_id"]), "The student is not enrolled in this course.")
        self.need(0 <= extra_pct <= 100 and 0 <= extra_attempts <= 3, "Extra time is 0 to 100 percent and extra attempts 0 to 3.", "E12")
        self.db.run("INSERT INTO accommodations (exam_id, student_id, extra_pct, extra_attempts, note) VALUES (?, ?, ?, ?, ?) ON CONFLICT(exam_id, student_id) DO UPDATE SET extra_pct = excluded.extra_pct, extra_attempts = excluded.extra_attempts, note = excluded.note",
                    [eid, student_id, extra_pct, extra_attempts, note[:200]])
        self.log(uid, "accommodation.save", f"EX{eid}", f"student {student_id}")
        return self.exam_detail(uid, eid)
