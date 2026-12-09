"""Taking exams, marking, proctor flags, regrades and results."""

from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Any

from logic import core
from logic.exams import ExamMixin


class AttemptMixin(ExamMixin):
    # ------------------------------------------------------------ student: list and start
    def my_exam_list(self, uid: int) -> list[dict[str, Any]]:
        out = []
        for r in self.db.rows("SELECT e.id FROM exams e JOIN enrollments en ON en.course_id = e.course_id WHERE en.student_id = ? AND e.status <> 'draft' ORDER BY e.opens DESC", [uid]):
            e = self.exam_summary(r["id"])
            e["used"] = int(self.db.value("SELECT COUNT(*) FROM attempts WHERE exam_id = ? AND student_id = ? AND status <> 'void'", [e["id"], uid]))
            e["allowed"] = self.allowed_attempts(e["id"], uid)
            best = self.db.row("SELECT id, pct, passed, status FROM attempts WHERE exam_id = ? AND student_id = ? AND pct IS NOT NULL ORDER BY pct DESC LIMIT 1", [e["id"], uid])
            e["best"] = best
            e["open_attempt"] = self.db.value("SELECT id FROM attempts WHERE exam_id = ? AND student_id = ? AND status = 'in_progress'", [e["id"], uid], 0)
            e["needs_code"] = bool(e.pop("access_code", ""))
            e["extra_pct"] = self.extra_pct(e["id"], uid)
            out.append(e)
        return out

    def allowed_attempts(self, eid: int, uid: int) -> int:
        base = int(self.db.value("SELECT attempts_allowed FROM exams WHERE id = ?", [eid], 1))
        return base + int(self.db.value("SELECT extra_attempts FROM accommodations WHERE exam_id = ? AND student_id = ?", [eid, uid], 0))

    def extra_pct(self, eid: int, uid: int) -> int:
        acc = int(self.db.value("SELECT extra_pct FROM accommodations WHERE exam_id = ? AND student_id = ?", [eid, uid], 0))
        return max(acc, int(self.db.value("SELECT extra_time_pct FROM users WHERE id = ?", [uid], 0)))

    def start_attempt(self, uid: int, eid: int, code: str = "") -> dict[str, Any]:
        self.need(self.role(uid) == "student", "Only students take exams.")
        e = self.exam(eid)
        self.need(e["status"] == "published", "This exam is not open.", "E1")
        self.need(self.enrolled(uid, e["course_id"]), "You are not enrolled in this course.", "E1")
        n = core.now()
        self.need(n >= core.parse(e["opens"]), "This exam has not opened yet.", "E1")
        self.need(n <= core.parse(e["closes"]), "This exam is closed.", "E1")
        self.need(not e["access_code"] or code.strip() == e["access_code"], "The access code is wrong.", "E1")
        running = self.db.value("SELECT id FROM attempts WHERE exam_id = ? AND student_id = ? AND status = 'in_progress'", [eid, uid], 0)
        if running:
            att = self.db.row("SELECT * FROM attempts WHERE id = ?", [running])
            if att and n <= core.parse(att["deadline"]):
                return {"attempt": int(running), "resumed": True}
            self.finish(int(running), auto=True)
        used = int(self.db.value("SELECT COUNT(*) FROM attempts WHERE exam_id = ? AND student_id = ? AND status <> 'void'", [eid, uid]))
        self.need(used < self.allowed_attempts(eid, uid), "You used all your attempts.", "E2")
        dl = core.deadline(n, e["minutes"], self.extra_pct(eid, uid), core.parse(e["closes"]))
        aid = self.db.insert("attempts", {"exam_id": eid, "student_id": uid, "number": used + 1, "started": core.stamp(n), "deadline": core.stamp(dl), "status": "in_progress", "flags": 0, "auto_submitted": 0})
        questions = self.pick_questions(e, aid)
        for i, (qid, pts) in enumerate(questions):
            opts = [o["id"] for o in self.db.rows("SELECT id FROM options WHERE question_id = ? ORDER BY pos", [qid])]
            order = core.shuffled(opts, aid, qid) if e["shuffle_options"] else opts
            self.db.insert("attempt_questions", {"attempt_id": aid, "question_id": qid, "pos": i + 1, "points": pts, "option_order": ",".join(str(x) for x in order)})
        self.log(uid, "attempt.start", f"A{aid}", e["title"])
        return {"attempt": aid, "resumed": False}

    def pick_questions(self, e: dict[str, Any], aid: int) -> list[tuple[int, float]]:
        """E5 and E6: fixed questions plus pool picks, shuffled with the attempt seed."""
        picked = [(int(r["question_id"]), float(r["points"])) for r in self.db.rows("SELECT question_id, points FROM exam_questions WHERE exam_id = ? ORDER BY pos", [e["id"]])]
        used = {q for q, _ in picked}
        for pool in self.db.rows("SELECT * FROM exam_pools WHERE exam_id = ?", [e["id"]]):
            cands = [c for c in self.pool_candidates(e["course_id"], pool["tag_id"], pool["difficulty"], e["id"]) if c not in used]
            core.seeded(aid, pool["id"]).shuffle(cands)
            for qid in cands[:pool["picks"]]:
                picked.append((qid, float(pool["points"])))
                used.add(qid)
        return core.shuffled(picked, aid) if e["shuffle_questions"] else picked

    # ------------------------------------------------------------ state, save, submit
    def own_attempt(self, uid: int, aid: int) -> dict[str, Any]:
        att = self.db.row("SELECT * FROM attempts WHERE id = ?", [aid])
        self.need(att is not None and att["student_id"] == uid, "Attempt not found.")
        assert att is not None
        return att

    def attempt_state(self, uid: int, aid: int) -> dict[str, Any]:
        att = self.own_attempt(uid, aid)
        e = self.exam(att["exam_id"])
        if att["status"] == "in_progress" and core.now() > core.parse(att["deadline"]):
            self.finish(aid, auto=True)                                  # E4
            att = self.own_attempt(uid, aid)
        qs = []
        for r in self.db.rows("SELECT aq.*, q.kind, q.prompt, q.difficulty, s.title AS section, s.pos AS section_pos, s.minutes AS section_minutes FROM attempt_questions aq "
                              "JOIN questions q ON q.id = aq.question_id LEFT JOIN exam_questions eq ON eq.exam_id = ? AND eq.question_id = aq.question_id "
                              "LEFT JOIN exam_sections s ON s.id = eq.section_id WHERE aq.attempt_id = ? ORDER BY aq.pos", [att["exam_id"], aid]):
            ans = self.db.row("SELECT response, flagged FROM answers WHERE attempt_id = ? AND question_id = ?", [aid, r["question_id"]]) or {"response": "", "flagged": 0}
            texts = {o["id"]: o["text"] for o in self.db.rows("SELECT id, text FROM options WHERE question_id = ?", [r["question_id"]])}
            r["options"] = [{"id": int(x), "text": texts.get(int(x), "")} for x in r["option_order"].split(",") if x]
            r["response"], r["flagged"] = ans["response"], bool(ans["flagged"])
            qs.append(r)
        remaining = max(0, int((core.parse(att["deadline"]) - core.now()).total_seconds())) if att["status"] == "in_progress" else 0
        return {"attempt": att, "exam": {k: e[k] for k in ("id", "title", "course_code", "course_title", "color", "minutes", "one_at_a_time", "negative_marking")}, "questions": qs, "remaining": remaining,
                "answered": sum(1 for q in qs if q["response"] != ""), "flagged": sum(1 for q in qs if q["flagged"])}

    def save_answer(self, uid: int, aid: int, qid: int, response: str, flagged: bool) -> dict[str, Any]:
        att = self.own_attempt(uid, aid)
        self.need(att["status"] == "in_progress", "This attempt is finished.", "E4")
        self.need(core.now() <= core.parse(att["deadline"]) + timedelta(seconds=5), "Time is up. Your answers were submitted.", "E4")
        self.need(bool(self.db.value("SELECT 1 FROM attempt_questions WHERE attempt_id = ? AND question_id = ?", [aid, qid], 0)), "That question is not in your attempt.")
        self.db.run("INSERT INTO answers (attempt_id, question_id, response, flagged, saved) VALUES (?, ?, ?, ?, ?) ON CONFLICT(attempt_id, question_id) DO UPDATE SET response = excluded.response, flagged = excluded.flagged, saved = excluded.saved",
                    [aid, qid, str(response)[:8000], 1 if flagged else 0, core.stamp()])
        return {"saved": core.stamp(), "answered": int(self.db.value("SELECT COUNT(*) FROM answers WHERE attempt_id = ? AND response <> ''", [aid]))}

    def submit_attempt(self, uid: int, aid: int) -> dict[str, Any]:
        att = self.own_attempt(uid, aid)
        self.need(att["status"] == "in_progress", "This attempt is already submitted.")
        late = core.now() > core.parse(att["deadline"])
        self.finish(aid, auto=late)
        return self.result(uid, aid)

    def finish(self, aid: int, auto: bool = False) -> None:
        att = self.db.row("SELECT * FROM attempts WHERE id = ?", [aid])
        assert att is not None
        e = self.exam(att["exam_id"])
        self.db.update("attempts", aid, {"status": "submitted", "submitted": core.stamp(), "auto_submitted": 1 if auto else 0})
        for r in self.db.rows("SELECT * FROM attempt_questions WHERE attempt_id = ?", [aid]):
            q = self.db.row("SELECT * FROM questions WHERE id = ?", [r["question_id"]])
            assert q is not None
            ans = self.db.row("SELECT * FROM answers WHERE attempt_id = ? AND question_id = ?", [aid, r["question_id"]])
            if ans is None:
                self.db.insert("answers", {"attempt_id": aid, "question_id": r["question_id"], "response": "", "flagged": 0, "saved": core.stamp()})
                ans = self.db.row("SELECT * FROM answers WHERE attempt_id = ? AND question_id = ?", [aid, r["question_id"]])
                assert ans is not None
            correct = {o["id"] for o in self.db.rows("SELECT id FROM options WHERE question_id = ? AND correct = 1", [q["id"]])}
            score = core.mark(q["kind"], r["points"], ans["response"], correct, q["numeric_answer"], q["numeric_tol"], q["short_answers"].split("|") if q["short_answers"] else [], self.penalty(att["exam_id"], q["id"], e["negative_marking"]))
            if score is not None:
                self.db.update("answers", ans["id"], {"score": round(score, 3)})
        self.total(aid)
        self.log(att["student_id"], "attempt.submit", f"A{aid}", "auto" if auto else "")

    def penalty(self, eid: int, qid: int, exam_negative: float) -> float:
        """E18: the wrong-answer penalty for one question: its section's own, or the exam's when the section inherits."""
        row = self.db.row("SELECT s.negative_marking FROM exam_questions eq JOIN exam_sections s ON s.id = eq.section_id WHERE eq.exam_id = ? AND eq.question_id = ?", [eid, qid])
        if row is None or row["negative_marking"] < 0:
            return exam_negative
        return row["negative_marking"]

    def total(self, aid: int) -> None:
        """E9 and E10: the attempt is graded only when no essay is waiting."""
        att = self.db.row("SELECT * FROM attempts WHERE id = ?", [aid])
        assert att is not None
        e = self.exam(att["exam_id"])
        max_score = float(self.db.value("SELECT COALESCE(SUM(points), 0) FROM attempt_questions WHERE attempt_id = ?", [aid]))
        waiting = int(self.db.value("SELECT COUNT(*) FROM answers WHERE attempt_id = ? AND score IS NULL", [aid]))
        score = max(0.0, float(self.db.value("SELECT COALESCE(SUM(score), 0) FROM answers WHERE attempt_id = ? AND score IS NOT NULL", [aid])))
        pct = round(100 * score / max_score, 1) if max_score else 0.0
        vals: dict[str, Any] = {"score": round(score, 2), "max_score": max_score, "pct": pct}
        if att["status"] != "void":
            vals["status"] = "submitted" if waiting else "graded"
            vals["passed"] = 1 if pct >= e["pass_pct"] else 0
        self.db.update("attempts", aid, vals)
        if not waiting and att["status"] != "void":
            self.after_graded(aid, e, pct)

    def after_graded(self, aid: int, e: dict[str, Any], pct: float) -> None:
        att = self.db.row("SELECT * FROM attempts WHERE id = ?", [aid])
        assert att is not None
        if not self.db.value("SELECT 1 FROM notifications WHERE user_id = ? AND link = ?", [att["student_id"], f"s/result/{aid}"], 0):
            self.notify(att["student_id"], f"Result ready: {e['title']}", f"{pct}% - {core.letter(pct)}", f"s/result/{aid}")
        if pct >= e["pass_pct"] and "certificate" in e["title"].lower() + e["description"].lower() and not self.db.value("SELECT 1 FROM certificates WHERE attempt_id = ?", [aid], 0):
            self.db.insert("certificates", {"attempt_id": aid, "code": "EH-" + secrets.token_hex(4).upper(), "issued": core.stamp()})     # E18

    # ------------------------------------------------------------ proctoring
    def add_flag(self, uid: int, aid: int, kind: str, detail: str = "") -> dict[str, Any]:
        att = self.own_attempt(uid, aid)
        self.need(att["status"] == "in_progress", "This attempt is finished.")
        self.need(kind in core.FLAG_KINDS, "Unknown flag.")
        self.db.insert("proctor_flags", {"attempt_id": aid, "kind": kind, "at": core.stamp(), "detail": detail[:200], "status": "open"})
        n = int(self.db.value("SELECT COUNT(*) FROM proctor_flags WHERE attempt_id = ? AND status = 'open'", [aid]))
        self.db.update("attempts", aid, {"flags": n})
        voided = n >= core.FLAG_VOID                                          # E13
        if voided:
            self.db.update("attempts", aid, {"status": "void", "submitted": core.stamp()})
        return {"flags": n, "review": n >= core.FLAG_REVIEW, "void": voided, "left": max(0, core.FLAG_VOID - n)}

    # ------------------------------------------------------------ results
    def can_see_answers(self, e: dict[str, Any], att: dict[str, Any]) -> bool:
        if att["status"] == "in_progress":
            return False
        mode = e["show_answers"]
        if mode == "never":
            return False
        if mode == "after_submit":
            return True
        return self.phase(e) == "closed"                                      # E14

    def result(self, uid: int, aid: int) -> dict[str, Any]:
        att = self.db.row("SELECT * FROM attempts WHERE id = ?", [aid])
        self.need(att is not None, "Attempt not found.")
        assert att is not None
        mgr = self.can_manage(uid, self.exam(att["exam_id"])["course_id"]) if self.is_examiner(uid) else False
        self.need(att["student_id"] == uid or mgr, "This is not your attempt.")
        e = self.exam(att["exam_id"])
        show = mgr or self.can_see_answers(e, att)
        out: dict[str, Any] = {"attempt": att, "exam": {k: e[k] for k in ("id", "title", "course_code", "course_title", "color", "pass_pct", "show_answers", "minutes")},
                               "letter": core.letter(att["pct"] or 0), "visible": show, "student": self.user(att["student_id"])["name"]}
        out["certificate"] = self.db.row("SELECT code, issued FROM certificates WHERE attempt_id = ?", [aid])
        rows = []
        for r in self.db.rows("SELECT aq.*, q.kind, q.prompt, q.explanation, q.numeric_answer, q.short_answers FROM attempt_questions aq JOIN questions q ON q.id = aq.question_id WHERE aq.attempt_id = ? ORDER BY aq.pos", [aid]):
            ans = self.db.row("SELECT * FROM answers WHERE attempt_id = ? AND question_id = ?", [aid, r["question_id"]]) or {}
            row = {"question_id": r["question_id"], "pos": r["pos"], "kind": r["kind"], "prompt": r["prompt"], "points": r["points"], "score": ans.get("score"), "feedback": ans.get("feedback", ""), "marked": ans.get("score") is not None}
            if show:
                opts = self.db.rows("SELECT id, text, correct FROM options WHERE question_id = ? ORDER BY pos", [r["question_id"]])
                row.update({"response": ans.get("response", ""), "options": opts, "explanation": r["explanation"], "numeric_answer": r["numeric_answer"], "short_answers": r["short_answers"]})
                row["regrade"] = self.db.row("SELECT status, reply FROM regrades WHERE attempt_id = ? AND question_id = ?", [aid, r["question_id"]])
            rows.append(row)
        out["questions"] = rows
        sec_of = {r["question_id"]: r for r in self.db.rows("SELECT eq.question_id, s.id AS section_id, s.title AS section, s.pos AS section_pos, s.minutes AS section_minutes FROM exam_questions eq JOIN exam_sections s ON s.id = eq.section_id WHERE eq.exam_id = ? ORDER BY s.pos", [e["id"]])}
        groups: dict[int, dict[str, Any]] = {}
        for row in rows:
            sec = sec_of.get(row["question_id"])
            if sec is None:
                continue
            row["section"] = sec["section"]
            g = groups.setdefault(sec["section_id"], {"id": sec["section_id"], "title": sec["section"], "pos": sec["section_pos"], "minutes": sec["section_minutes"], "questions": 0, "marks": 0.0, "score": 0.0, "marked": 0})
            g["questions"] += 1
            g["marks"] += float(row["points"] or 0)
            if row["score"] is not None:
                g["score"] += float(row["score"])
                g["marked"] += 1
        out["sections"] = [groups[k] for k in sorted(groups)]
        out["flags"] = self.db.rows("SELECT kind, at, status FROM proctor_flags WHERE attempt_id = ? ORDER BY id", [aid]) if mgr else []
        return out

    def my_results(self, uid: int) -> list[dict[str, Any]]:
        rows = self.db.rows("SELECT a.id, a.number, a.pct, a.score, a.max_score, a.passed, a.status, a.submitted, a.flags, e.title, c.code, c.color FROM attempts a JOIN exams e ON e.id = a.exam_id JOIN courses c ON c.id = e.course_id WHERE a.student_id = ? AND a.status <> 'in_progress' ORDER BY a.submitted DESC", [uid])
        for r in rows:
            r["letter"] = core.letter(r["pct"] or 0)
        return rows

    # ------------------------------------------------------------ examiner: marking
    def marking_queue(self, uid: int) -> list[dict[str, Any]]:
        self.need(self.is_examiner(uid), "Only examiners mark answers.")
        sql = ("SELECT a.id AS answer_id, a.attempt_id, a.question_id, a.response, q.prompt, q.points, e.title AS exam, c.code, u.name AS student, t.submitted FROM answers a "
               "JOIN attempts t ON t.id = a.attempt_id JOIN questions q ON q.id = a.question_id JOIN exams e ON e.id = t.exam_id JOIN courses c ON c.id = e.course_id JOIN users u ON u.id = t.student_id "
               "WHERE q.kind = 'essay' AND a.score IS NULL AND t.status = 'submitted'")
        args: list[Any] = []
        if not self.is_admin(uid):
            sql += " AND c.examiner_id = ?"
            args.append(uid)
        rows = self.db.rows(sql + " ORDER BY t.submitted LIMIT 100", args)
        for r in rows:
            r["rubric"] = self.db.rows("SELECT criterion, max_points FROM rubrics WHERE question_id = ?", [r["question_id"]])
            pts = self.db.value("SELECT points FROM attempt_questions WHERE attempt_id = ? AND question_id = ?", [r["attempt_id"], r["question_id"]], r["points"])
            r["points"] = pts
        return rows

    def mark_answer(self, uid: int, aid: int, qid: int, score: float, feedback: str) -> dict[str, Any]:
        att = self.db.row("SELECT * FROM attempts WHERE id = ?", [aid])
        self.need(att is not None, "Attempt not found.")
        assert att is not None
        e = self.exam(att["exam_id"])
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        aq = self.db.row("SELECT * FROM attempt_questions WHERE attempt_id = ? AND question_id = ?", [aid, qid])
        self.need(aq is not None, "Question not in this attempt.")
        assert aq is not None
        self.need(0 <= score <= aq["points"], f"The score is 0 to {aq['points']}.", "E9")
        self.db.run("UPDATE answers SET score = ?, graded_by = ?, feedback = ? WHERE attempt_id = ? AND question_id = ?", [score, uid, feedback[:400], aid, qid])
        self.total(aid)
        self.log(uid, "answer.mark", f"A{aid}/Q{qid}", str(score))
        return {"attempt": self.db.row("SELECT status, pct, passed FROM attempts WHERE id = ?", [aid])}

    # ------------------------------------------------------------ regrades (E15)
    def request_regrade(self, uid: int, aid: int, qid: int, reason: str) -> dict[str, Any]:
        att = self.own_attempt(uid, aid)
        self.need(att["status"] == "graded", "You can ask for a regrade after the exam is fully marked.", "E15")
        q = self.db.row("SELECT kind FROM questions WHERE id = ?", [qid])
        self.need(q is not None and q["kind"] in ("essay", "short"), "Only essay and short answers can be regraded.", "E15")
        self.need(len(reason.strip()) >= 10, "Explain your request (at least 10 characters).", "E15")
        self.need(not self.db.value("SELECT 1 FROM regrades WHERE attempt_id = ? AND question_id = ?", [aid, qid], 0), "You already asked about this question.", "E15")
        rid = self.db.insert("regrades", {"attempt_id": aid, "question_id": qid, "reason": reason.strip()[:400], "status": "open", "reply": "", "created": core.stamp()})
        e = self.exam(att["exam_id"])
        self.notify(e["examiner_id"], f"Regrade request: {e['title']}", reason[:80], "x/regrades")
        return {"id": rid}

    def regrade_list(self, uid: int) -> list[dict[str, Any]]:
        self.need(self.is_examiner(uid), "Only examiners answer regrade requests.")
        sql = ("SELECT r.*, q.prompt, a.response, a.score, aq.points, e.title AS exam, c.code, u.name AS student FROM regrades r JOIN attempts t ON t.id = r.attempt_id JOIN questions q ON q.id = r.question_id "
               "JOIN answers a ON a.attempt_id = r.attempt_id AND a.question_id = r.question_id JOIN attempt_questions aq ON aq.attempt_id = r.attempt_id AND aq.question_id = r.question_id "
               "JOIN exams e ON e.id = t.exam_id JOIN courses c ON c.id = e.course_id JOIN users u ON u.id = t.student_id WHERE 1 = 1")
        args: list[Any] = []
        if not self.is_admin(uid):
            sql += " AND c.examiner_id = ?"
            args.append(uid)
        return self.db.rows(sql + " ORDER BY r.status = 'open' DESC, r.id DESC LIMIT 100", args)

    def decide_regrade(self, uid: int, rid: int, accept: bool, new_score: float, reply: str) -> dict[str, Any]:
        r = self.db.row("SELECT * FROM regrades WHERE id = ?", [rid])
        self.need(r is not None and r["status"] == "open", "Request not found or already answered.")
        assert r is not None
        att = self.db.row("SELECT * FROM attempts WHERE id = ?", [r["attempt_id"]])
        assert att is not None
        e = self.exam(att["exam_id"])
        self.need(self.can_manage(uid, e["course_id"]), "This is not your exam.")
        if accept:
            pts = self.db.value("SELECT points FROM attempt_questions WHERE attempt_id = ? AND question_id = ?", [r["attempt_id"], r["question_id"]], 0)
            self.need(0 <= new_score <= pts, f"The new score is 0 to {pts}.")
            self.db.run("UPDATE answers SET score = ?, graded_by = ? WHERE attempt_id = ? AND question_id = ?", [new_score, uid, r["attempt_id"], r["question_id"]])
            self.total(r["attempt_id"])
        self.db.update("regrades", rid, {"status": "accepted" if accept else "rejected", "reply": reply[:300], "new_score": new_score if accept else None})
        self.notify(att["student_id"], "Regrade " + ("accepted" if accept else "rejected"), reply[:80], f"s/result/{att['id']}")
        return {"ok": True}
