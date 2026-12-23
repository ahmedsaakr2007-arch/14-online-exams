"""JSON routes of the ExamHall web app. The signed-in person is passed as ?u=ID."""

from __future__ import annotations

from typing import Any, Callable

from logic.hub import ExamHallHub

Route = Callable[[dict, dict], Any]


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def build_routes(hub: ExamHallHub) -> dict[str, Route]:
    def me(q: dict, b: dict) -> int:
        return _int(q.get("u", b.get("u")), 0)

    def examiner(fn: Route) -> Route:
        def inner(q: dict, b: dict) -> Any:
            hub.need(hub.is_examiner(me(q, b)), "Only examiners and admins can open this.")
            return fn(q, b)
        return inner

    def admin(fn: Route) -> Route:
        def inner(q: dict, b: dict) -> Any:
            hub.need(hub.is_admin(me(q, b)), "Only admins can open this.")
            return fn(q, b)
        return inner

    def signin(q: dict, b: dict) -> Any:

        """The demo account the listing hands out. Nothing changes here."""

        hub.need(str(b.get("user", "")).strip().lower() == "demo" and str(b.get("pass", "")) == "demo1234",

                 "Wrong username or password.")

        return {"ok": True}


    routes: dict[str, Route] = {
        "/api/who": lambda q, b: hub.who(),

        "/api/signin": signin,
        "/api/lookups": lambda q, b: hub.lookups(),
        "/api/search": lambda q, b: hub.search(me(q, b), q.get("q", "")),
        "/api/notifications": lambda q, b: hub.notifications(me(q, b)),
        "/api/notifications/read": lambda q, b: hub.read_notifications(me(q, b)),
        "/api/courses": lambda q, b: hub.courses_for(me(q, b)),
        # student
        "/api/student/home": lambda q, b: hub.student_home(me(q, b)),
        "/api/student/exams": lambda q, b: hub.my_exam_list(me(q, b)),
        "/api/student/results": lambda q, b: hub.my_results(me(q, b)),
        "/api/attempt/start": lambda q, b: hub.start_attempt(me(q, b), _int(b.get("exam")), str(b.get("code", ""))),
        "/api/attempt": lambda q, b: hub.attempt_state(me(q, b), _int(q.get("id"))),
        "/api/attempt/save": lambda q, b: hub.save_answer(me(q, b), _int(b.get("attempt")), _int(b.get("question")), str(b.get("response", "")), bool(b.get("flagged"))),
        "/api/attempt/submit": lambda q, b: hub.submit_attempt(me(q, b), _int(b.get("attempt"))),
        "/api/attempt/flag": lambda q, b: hub.add_flag(me(q, b), _int(b.get("attempt")), str(b.get("kind", "")), str(b.get("detail", ""))),
        "/api/result": lambda q, b: hub.result(me(q, b), _int(q.get("id"))),
        "/api/regrade/request": lambda q, b: hub.request_regrade(me(q, b), _int(b.get("attempt")), _int(b.get("question")), str(b.get("reason", ""))),
        # live quiz
        "/api/live": lambda q, b: hub.live_list(me(q, b)),
        "/api/live/view": lambda q, b: hub.live_view(me(q, b), _int(q.get("id"))),
        "/api/live/join": lambda q, b: hub.join_live(me(q, b), str(b.get("pin", "")), str(b.get("nickname", ""))),
        "/api/live/answer": lambda q, b: hub.live_answer(me(q, b), _int(b.get("id")), _int(b.get("option")), _int(b.get("ms"))),
        "/api/live/create": lambda q, b: hub.create_live(me(q, b), _int(b.get("course")), str(b.get("title", "")), [_int(x) for x in b.get("questions", [])], _int(b.get("seconds"), 20)),
        "/api/live/step": lambda q, b: hub.live_step(me(q, b), _int(b.get("id")), str(b.get("action", ""))),
        # examiner
        "/api/console": examiner(lambda q, b: hub.console(me(q, b))),
        "/api/bank": lambda q, b: hub.bank(me(q, b), _int(q.get("course")), q.get("kind", ""), q.get("difficulty", ""), q.get("tag", ""), q.get("text", "")),
        "/api/question/save": lambda q, b: hub.save_question(me(q, b), b),
        "/api/question/retire": lambda q, b: hub.retire_question(me(q, b), _int(b.get("id"))),
        "/api/exams": lambda q, b: hub.my_exams(me(q, b)),
        "/api/exam": lambda q, b: hub.exam_detail(me(q, b), _int(q.get("id"))),
        "/api/exam/save": lambda q, b: hub.save_exam(me(q, b), b),
        "/api/exam/questions": lambda q, b: hub.exam_add_questions(me(q, b), _int(b.get("exam")), [_int(x) for x in b.get("ids", [])], _f(b.get("points"))),
        "/api/exam/question/remove": lambda q, b: hub.exam_remove_question(me(q, b), _int(b.get("exam")), _int(b.get("question"))),
        "/api/exam/pool": lambda q, b: hub.exam_add_pool(me(q, b), _int(b.get("exam")), str(b.get("tag", "")), str(b.get("difficulty", "")), _int(b.get("picks")), _f(b.get("points"), 1)),
        "/api/exam/pool/remove": lambda q, b: hub.exam_remove_pool(me(q, b), _int(b.get("exam")), _int(b.get("pool"))),
        "/api/exam/section/save": lambda q, b: hub.save_section(me(q, b), _int(b.get("exam")), b),
        "/api/exam/section/remove": lambda q, b: hub.remove_section(me(q, b), _int(b.get("exam")), _int(b.get("section"))),
        "/api/exam/question/section": lambda q, b: hub.set_question_section(me(q, b), _int(b.get("exam")), _int(b.get("question")), _int(b.get("section"))),
        "/api/exam/status": lambda q, b: hub.set_exam_status(me(q, b), _int(b.get("exam")), str(b.get("status", ""))),
        "/api/exam/accommodation": lambda q, b: hub.set_accommodation(me(q, b), _int(b.get("exam")), _int(b.get("student")), _int(b.get("extra_pct")), _int(b.get("extra_attempts")), str(b.get("note", ""))),
        "/api/exam/results": lambda q, b: hub.exam_results(me(q, b), _int(q.get("id"))),
        "/api/marking": lambda q, b: hub.marking_queue(me(q, b)),
        "/api/marking/save": lambda q, b: hub.mark_answer(me(q, b), _int(b.get("attempt")), _int(b.get("question")), _f(b.get("score")), str(b.get("feedback", ""))),
        "/api/regrades": lambda q, b: hub.regrade_list(me(q, b)),
        "/api/regrade/decide": lambda q, b: hub.decide_regrade(me(q, b), _int(b.get("id")), bool(b.get("accept")), _f(b.get("score")), str(b.get("reply", ""))),
        "/api/flags": lambda q, b: hub.flag_queue(me(q, b)),
        "/api/flags/review": lambda q, b: hub.review_flags(me(q, b), _int(b.get("attempt")), str(b.get("verdict", ""))),
        "/api/roster": lambda q, b: hub.roster(me(q, b), _int(q.get("course"))),
        "/api/announce": lambda q, b: hub.post_announcement(me(q, b), _int(b.get("course")), str(b.get("title", "")), str(b.get("body", ""))),
        # admin
        "/api/dashboard": admin(lambda q, b: hub.dashboard()),
        "/api/reports": admin(lambda q, b: hub.reports()),
        "/api/people": admin(lambda q, b: hub.people(q.get("q", ""))),
        "/api/user/set": lambda q, b: hub.set_user(me(q, b), _int(b.get("id")), str(b.get("field", "")), b.get("value")),
        "/api/activity": admin(lambda q, b: hub.activity()),
        "/api/settings/save": lambda q, b: hub.save_settings(me(q, b), b),
    }
    return routes
