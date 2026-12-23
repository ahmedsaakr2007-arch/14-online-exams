"""Check the web build locally: the page loads, the API answers, each visitor
gets their own database, and ending the demo really throws it away."""
import json
import os
import sys
import threading
import urllib.request
import http.cookiejar
from wsgiref.simple_server import make_server, WSGIRequestHandler

REPO = os.environ.get("APP_REPO", "/workspace/repos/08-attendance-and-payroll")
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "api"))
import index as adapter  # noqa: E402


class Quiet(WSGIRequestHandler):
    def log_message(self, *a):
        return


srv = make_server("127.0.0.1", 5078, adapter.application, handler_class=Quiet)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:5078"
results = []


def ok(name, cond, detail=""):
    results.append(cond)
    print(("PASS " if cond else "FAIL ") + name + ((" — " + str(detail)) if detail else ""))


class C:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def get(self, path):
        with self.op.open(BASE + path) as r:
            return r.status, r.read().decode()

    def post(self, path, data=None):
        req = urllib.request.Request(BASE + path, data=json.dumps(data or {}).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with self.op.open(req) as r:
            return r.status, r.read().decode()


a = C()
st, page = a.get("/")
ok("الصفحة بتفتح", st == 200 and "demo-bar" in page, st)
ok("شريط التجربة فيه زرار إنهاء", "demo-end" in page)
st, who = a.get("/api/who")
ok("الـ API بيرد", st == 200 and len(who) > 2, who[:100])
st, lookups = a.get("/api/lookups")
ok("بيانات العرض موجودة", st == 200 and len(lookups) > 10, lookups[:80])

b = C()
b.get("/api/who")
files = [f for f in os.listdir("/tmp") if f.endswith(".db") and "-" in f and "template" not in f]
ok("كل زائر له قاعدة لوحده", len(adapter._hubs) >= 2, sorted(adapter._hubs)[:2])
ok("وملف قاعدة لكل زائر", len(files) >= 2, files[:3])

st, ended = a.post("/api/__demo/end")
ok("إنهاء التجربة بيرد", st == 200 and "ended" in ended, ended[:60])
after = [f for f in os.listdir("/tmp") if f.endswith(".db") and "-" in f and "template" not in f]
ok("ملف الزائر اتمسح بعد الإنهاء", len(after) == len(files) - 1, "%d → %d" % (len(files), len(after)))

st, css = a.get("/kit.css")
ok("الملفات الثابتة بتتخدم", st == 200 and len(css) > 100, st)

srv.shutdown()
print("\n=== %d/%d ===" % (sum(1 for r in results if r), len(results)))
