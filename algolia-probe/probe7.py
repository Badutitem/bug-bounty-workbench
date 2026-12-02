#!/usr/bin/env python3
"""Probe Fase 7 Algolia - unretrievableAttributes.

Owner menandai field "secret" sebagai unretrievable di probe_allowed,
lalu dicek apakah kunci restricted tetap bisa menarik field itu.

Setup (admin): PUT settings unretrievableAttributes=["secret"] di IA,
tambah record secret-001 berisi marker SECR3TM4RK9, tunggu task.
- U1: R search IA attributesToRetrieve=* -> 200, marker TIDAK BOLEH ada.
- U2: R search IA attributesToRetrieve=["secret"] -> 200, marker TIDAK
      BOLEH ada (minta langsung field yang disembunyikan).
- U3: R browse IA -> 200, marker TIDAK BOLEH ada.
- U4: O search IA attributesToRetrieve=* -> 200, marker HARUS ada
      (kontrol: setting jalan dan owner bisa lihat fieldnya).
- U5: R search IB attributesToRetrieve=* -> 403 (kontrol: index
      terlarang tetap tertutup).
Cleanup (admin): hapus secret-001, kembalikan unretrievableAttributes=[].

Lead HANYA bila marker muncul di respons kunci restricted. Itu berarti
field yang dinyatakan unretrievable bocor lewat parameter search.

Pakai: set -a; source .env; set +a; python3 probe7.py
Butuh di env: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY.
Tulis results7.json (gitignored). Keluar 0 bila semua sesuai harapan,
2 bila ada yang perlu dicek manual.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

APP_ID = os.environ.get("OWNER_APP_ID", "")
ADMIN_KEY = os.environ.get("OWNER_ADMIN_KEY", "")
ATK_KEY = os.environ.get("ATK_KEY", "")
ALLOWED = os.environ.get("PROBE_ALLOWED_INDEX", "probe_allowed")
FORBIDDEN = os.environ.get("PROBE_FORBIDDEN_INDEX", "probe_forbidden")
MARK_ALLOW = "ALLOWD7K2Q9"
MARK_SECRET = "SECR3TM4RK9"
BASE = "https://%s-dsn.algolia.net/1" % APP_ID

if not APP_ID or not ADMIN_KEY or not ATK_KEY:
    print("env wajib diisi: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY")
    sys.exit(1)

if APP_ID not in ("V6XQZCPYUM", "N0DCW1S2YD"):
    print("App ID %s bukan app probe yang dikenal, berhenti." % APP_ID)
    sys.exit(1)


def call(method, path, key, body=None):
    req = urllib.request.Request(BASE + path,
                                 data=json.dumps(body).encode()
                                 if body is not None else None,
                                 method=method)
    req.add_header("X-Algolia-Application-Id", APP_ID)
    req.add_header("X-Algolia-API-Key", key)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return 0, "ERROR %s" % e


def wait_task(index, task_id, tries=60):
    last = "?"
    for _ in range(tries):
        status, text = call("GET", "/indexes/%s/task/%s" % (index, task_id),
                            ADMIN_KEY)
        try:
            last = json.loads(text).get("status", "?")
            if last == "published":
                return True
        except Exception:
            pass
        time.sleep(1)
    print("task %s tidak published sesudah %ds, status terakhir: %s"
          % (task_id, tries, last))
    return False


def task_id_of(text):
    try:
        return json.loads(text).get("taskID")
    except Exception:
        return None


print("== Fase 7: unretrievableAttributes (setup admin) ==")
status, text = call("PUT", "/indexes/%s/settings" % ALLOWED, ADMIN_KEY,
                    {"unretrievableAttributes": ["secret"]})
print("set settings: %s" % status)
tid = task_id_of(text)
if tid:
    print("tunggu task settings: %s" % wait_task(ALLOWED, tid))
status, text = call("POST", "/indexes/%s" % ALLOWED, ADMIN_KEY,
                    {"objectID": "secret-001", "title": "dummy",
                     "secret": MARK_SECRET})
print("tambah secret-001: %s" % status)
tid = task_id_of(text)
if tid:
    print("tunggu task record: %s" % wait_task(ALLOWED, tid))

# GERBANG: record HARUS sudah bisa dicari owner sebelum tes R jalan.
# Kalau gerbang gagal, tes R tidak sah - cleanup lalu berhenti.
_, gate_text = call("POST", "/indexes/%s/query" % ALLOWED, ADMIN_KEY,
                    {"params": "query=&attributesToRetrieve=*"})
if MARK_SECRET not in gate_text:
    print("SETUP GAGAL: record secret-001 belum terindeks, tes dibatalkan")
    status, _ = call("DELETE", "/indexes/%s/secret-001" % ALLOWED,
                     ADMIN_KEY)
    print("hapus secret-001: %s" % status)
    status, _ = call("PUT", "/indexes/%s/settings" % ALLOWED, ADMIN_KEY,
                     {"unretrievableAttributes": []})
    print("kembalikan settings: %s" % status)
    sys.exit(3)
print("gerbang lolos: owner bisa lihat marker secret-001")

CHECKS = []


def check(cid, desc, method, path, key, body, expect, secret_must,
          marker=None):
    status, text = call(method, path, key, body)
    has_secret = MARK_SECRET in text
    has_marker = (MARK_ALLOW in text) if marker == "allow" else None
    lead = (has_secret and secret_must == "absent")
    ok = (status == expect) and (has_secret == (secret_must == "present")) \
        and not lead
    CHECKS.append({"id": cid, "desc": desc, "status": status,
                   "expect": expect, "secret_seen": has_secret,
                   "marker": has_marker, "lead": lead, "ok": ok,
                   "body_snip": text[:200]})
    print("%s %-32s %s (harap %s) secret=%s lead=%s %s" % (
        cid, desc, status, expect, has_secret, lead,
        "OK" if ok else "CEK!"))
    time.sleep(0.5)


print("== Fase 7: tes kunci restricted ==")
check("U1", "R search IA attrs=*", "POST",
      "/indexes/%s/query" % ALLOWED, ATK_KEY,
      {"params": "query=&attributesToRetrieve=*"}, 200, "absent",
      marker="allow")
check("U2", "R search IA attrs=secret", "POST",
      "/indexes/%s/query" % ALLOWED, ATK_KEY,
      {"params": "query=&attributesToRetrieve=secret"}, 200, "absent")
check("U3", "R browse IA", "POST", "/indexes/%s/browse" % ALLOWED,
      ATK_KEY, {}, 403, "absent", marker="allow")
check("U4", "O search IA attrs=*", "POST",
      "/indexes/%s/query" % ALLOWED, ADMIN_KEY,
      {"params": "query=&attributesToRetrieve=*"}, 200, "present",
      marker="allow")
check("U5", "R search IB attrs=*", "POST",
      "/indexes/%s/query" % FORBIDDEN, ATK_KEY,
      {"params": "query=&attributesToRetrieve=*"}, 403, "absent")

print("== Fase 7: cleanup admin ==")
status, _ = call("DELETE", "/indexes/%s/secret-001" % ALLOWED, ADMIN_KEY)
print("hapus secret-001: %s" % status)
status, _ = call("PUT", "/indexes/%s/settings" % ALLOWED, ADMIN_KEY,
                 {"unretrievableAttributes": []})
print("kembalikan settings: %s" % status)

bad = [c["id"] for c in CHECKS if not c["ok"]]
print("\n%d/%d sesuai harapan." % (len(CHECKS) - len(bad), len(CHECKS)))
if bad:
    print("Yang perlu dicek manual:", bad)
with open("results7.json", "w") as f:
    json.dump(CHECKS, f, indent=2)
sys.exit(2 if bad else 0)
