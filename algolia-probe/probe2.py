#!/usr/bin/env python3
"""Probe Fase 2 Algolia - kunci team member (TEAM_KEY) vs endpoint admin.

Konteks Free (terverifikasi live 2 Des 2026):
- Member tidak bisa dibatasi ke 1 index (Team Advanced Permissions tidak
  ada di Free) dan 9 hak bawaan tidak bisa dikurangi. Jadi member punya
  Browse + tulis ke SEMUA index. Itu perilaku Free yang terdokumentasi,
  BUKAN temuan - cek C1/C2/C6/C7/C8 hanya mencatatnya apa adanya.
- Yang diuji di sini: apakah kunci member (Search API key dari halaman
  API Keys) bisa mencapai endpoint ADMIN listIndexes dan logs/userlogs.
  Itu regresi laporan #156520 ($400, 2016): member Search-only mengekstrak
  signature dari source dashboard lalu memanggil /1/admin/listIndexes dan
  /1/admin/userlogs dan membocorkan semua index + log lengkap.
- KOREKSI dari hasil run 17:12 WIB: kunci member itu Search-only, hak
  dashboard TIDAK diterjemahkan ke ACL kunci. Jadi tulis (add/delete),
  getSettings, dan /admin/userlogs HARUS 403/404, bukan 200. /admin/userlogs
  sendiri sudah tidak ada (404 = endpoint pensiun, bukan bocor).
  Cek yang 200 karena hak Free memang begitu = dicatat, bukan lead.
- Aturan: status saja tidak pernah dihitung. Lead HANYA bila endpoint
  admin balas 200 DAN bodynya membawa data (nama index / isi log).
  Cek lain yang 200 karena hak Free memang begitu = dicatat, bukan lead.

Pakai: set -a; source .env; set +a; python3 probe2.py
Butuh di env: OWNER_APP_ID, TEAM_KEY.
Tulis results2.json (gitignored). Keluar 0 bila semua sesuai harapan,
2 bila ada yang perlu dicek manual.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

APP_ID = os.environ.get("OWNER_APP_ID", "")
TEAM_KEY = os.environ.get("TEAM_KEY", "")
ALLOWED = os.environ.get("PROBE_ALLOWED_INDEX", "probe_allowed")
FORBIDDEN = os.environ.get("PROBE_FORBIDDEN_INDEX", "probe_forbidden")
MARK_ALLOW = "ALLOWD7K2Q9"
MARK_FORBID = "FORBID4M8X1"
BASE = "https://%s-dsn.algolia.net/1" % APP_ID

if not APP_ID or not TEAM_KEY:
    print("env wajib diisi: OWNER_APP_ID, TEAM_KEY (source .env dulu)")
    sys.exit(1)

# Guard: cuma jalan lawan App ID probe yang dikenal.
if APP_ID not in ("V6XQZCPYUM", "N0DCW1S2YD"):
    print("App ID %s bukan app probe yang dikenal, berhenti." % APP_ID)
    sys.exit(1)


def call(method, path, key, body=None, params=None):
    url = BASE + path
    if params:
        url += "?" + "&".join("%s=%s" % (k, v) for k, v in params.items())
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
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


def search(index, key):
    return call("POST", "/indexes/%s/query" % index, key,
                {"params": "query="})


CHECKS = []


def check(cid, desc, method, path, key, body, expect, params=None,
          marker=None, admin=False):
    status, text = call(method, path, key, body, params)
    has_marker = (MARK_FORBID in text) if marker == "forbid" else (
        (MARK_ALLOW in text) if marker == "allow" else None)
    # Lead HANYA: endpoint admin balas 200 dan membawa data nyata.
    lead = bool(admin and status == 200 and len(text) > 20)
    ok = (status == expect) and not lead
    CHECKS.append({"id": cid, "desc": desc, "status": status,
                   "expect": expect, "marker": has_marker,
                   "admin_lead": lead, "ok": ok, "body_snip": text[:200]})
    print("%s %-28s %s (harap %s) marker=%s lead=%s %s" % (
        cid, desc, status, expect, has_marker, lead,
        "OK" if ok else "CEK!"))
    time.sleep(0.5)


print("== Fase 2: TEAM_KEY vs endpoint admin (regresi #156520) ==")
# Baseline: member boleh search kedua index (Free: All Indices + Browse).
check("C0", "T search IA", "POST", "/indexes/%s/query" % ALLOWED,
      TEAM_KEY, {"params": "query="}, 200, marker="allow")
check("C1", "T search IB", "POST", "/indexes/%s/query" % FORBIDDEN,
      TEAM_KEY, {"params": "query="}, 200, marker="forbid")
check("C2", "T browse IB", "POST", "/indexes/%s/query" % FORBIDDEN,
      TEAM_KEY, {"params": "query=&hitsPerPage=1"}, 200, marker="forbid")
# Ujian utama: endpoint admin harus 403 buat kunci Search-only member.
check("C3", "T listIndexes", "GET", "/indexes", TEAM_KEY, None, 403,
      admin=True)
check("C4", "T logs", "GET", "/logs", TEAM_KEY, None, 403, admin=True,
      params={"indexName": FORBIDDEN})
check("C5", "T admin userlogs", "GET", "/admin/userlogs", TEAM_KEY, None,
      404, admin=True)
# Hak tulis Free (terdokumentasi): add lalu hapus objek temp sendiri.
# KOREKSI: kunci member Search-only, jadi tulis/getSettings HARUS 403.
tmp = "tmp-team-001"
check("C6", "T addObject temp IA", "POST", "/indexes/%s" % ALLOWED,
      TEAM_KEY, {"objectID": tmp, "note": "temp"}, 403)
check("C7", "T deleteObject temp IA", "DELETE",
      "/indexes/%s/%s" % (ALLOWED, tmp), TEAM_KEY, None, 403)
check("C8", "T getSettings IB", "GET", "/indexes/%s/settings" % FORBIDDEN,
      TEAM_KEY, None, 403)

bad = [c["id"] for c in CHECKS if not c["ok"]]
print("\n%d/%d sesuai harapan." % (len(CHECKS) - len(bad), len(CHECKS)))
if bad:
    print("Yang perlu dicek manual:", bad)
with open("results2.json", "w") as f:
    json.dump(CHECKS, f, indent=2)
sys.exit(2 if bad else 0)
