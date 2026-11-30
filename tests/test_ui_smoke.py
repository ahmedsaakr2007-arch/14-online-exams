"""Smoke test of the ExamHall web app: the server starts, every API route answers and every page opens.

The API part needs only the standard library. The browser part skips itself when Playwright is missing:

    pip install playwright && playwright install chromium
    python tests/test_ui_smoke.py
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
PAGES_S = ["s/home", "s/exams", "s/exam/3", "s/results", "s/result/1", "s/live", "s/courses", "s/alerts"]
PAGES_X = ["x/console", "x/bank", "x/exams", "x/builder/3", "x/builder/6", "x/results/3", "x/marking", "x/regrades", "x/flags", "x/live", "x/roster"]
PAGES_A = ["a/dashboard", "a/reports", "a/people", "a/activity", "a/settings"]

try:
    from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]
except ImportError:
    sync_playwright = None  # type: ignore[assignment]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class SmokeTest(unittest.TestCase):
    proc: subprocess.Popen
    port: int

    @classmethod
    def setUpClass(cls):
        cls.port = _free_port()
        env = dict(os.environ, PORT=str(cls.port), APP_DB=os.path.join(tempfile.mkdtemp(), "t.db"), NO_BROWSER="1")
        cls.proc = subprocess.Popen([sys.executable, "app.py"], cwd=PROJECT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            with socket.socket() as sock:
                if sock.connect_ex(("127.0.0.1", cls.port)) == 0:
                    return
            time.sleep(0.5)
        raise RuntimeError("server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()

    def get(self, path: str) -> bytes:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=30) as resp:
            return resp.read()

    def test_index_and_assets(self):
        self.assertIn(b"<div", self.get("/"))
        for asset in ("/theme.css", "/app-core.js", "/app-student.js", "/app-exam.js", "/app-admin.js", "/app-boot.js", "/kit.js", "/i18n-data.js"):
            self.assertTrue(self.get(asset))

    def test_demo_data_is_seeded_on_first_run(self):
        self.assertGreaterEqual(len(json.loads(self.get("/api/bank?u=2"))), 20)
        self.assertGreaterEqual(len(json.loads(self.get("/api/people?u=1"))), 100)
        self.assertGreaterEqual(len(json.loads(self.get("/api/student/exams?u=8"))), 20)

    def test_api_routes_answer_json(self):
        for route in ("/api/who", "/api/lookups", "/api/student/home?u=8", "/api/student/exams?u=8", "/api/student/results?u=8", "/api/result?u=8&id=1", "/api/live?u=8", "/api/courses?u=8",
                      "/api/notifications?u=8", "/api/search?u=8&q=exam", "/api/console?u=2", "/api/bank?u=2", "/api/exams?u=2", "/api/exam?u=2&id=3", "/api/exam/results?u=2&id=3",
                      "/api/marking?u=2", "/api/regrades?u=2", "/api/flags?u=2", "/api/live?u=2", "/api/dashboard?u=1", "/api/reports?u=1", "/api/people?u=1", "/api/activity?u=1"):
            self.assertIsNotNone(json.loads(self.get(route)), route)

    def test_students_cannot_open_examiner_or_admin_routes(self):
        for route in ("/api/console?u=8", "/api/dashboard?u=8", "/api/dashboard?u=2", "/api/marking?u=8"):
            with self.assertRaises(urllib.error.HTTPError, msg=route) as ctx:
                self.get(route)
            self.assertIn(ctx.exception.code, (400, 403))

    def test_unknown_api_route_is_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/api/nope")
        self.assertEqual(ctx.exception.code, 404)

    @unittest.skipIf(sync_playwright is None, "Playwright is not installed")
    def test_every_page_opens_without_errors(self):
        assert sync_playwright is not None
        with sync_playwright() as pw:
            exe = next((c for c in (os.environ.get("CHROME_PATH"), "/usr/bin/google-chrome") if c and os.path.exists(c)), None)
            try:
                browser = pw.chromium.launch(executable_path=exe, args=["--no-sandbox"])
            except Exception as exc:                       # no browser installed: skip, do not fail
                self.skipTest(f"no browser available: {exc}".splitlines()[0])
            errors: list[str] = []
            for uid, mode, pages in (("8", "s", PAGES_S), ("2", "x", PAGES_X), ("1", "a", PAGES_A)):
                ctx = browser.new_context()
                ctx.add_init_script(f"localStorage.setItem('eh_u','{uid}');localStorage.setItem('eh_mode','{mode}')")
                page = ctx.new_page()
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{self.port}/#/{pages[0]}")
                for name in pages:
                    page.evaluate("h => { location.hash = h }", "#/" + name)
                    page.wait_for_timeout(600)
                    self.assertTrue(page.inner_text("body").strip(), name)
                ctx.close()
            self.assertEqual(errors, [])
            browser.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
