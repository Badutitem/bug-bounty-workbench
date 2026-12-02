#!/usr/bin/env python3
"""Probe Fase 6 Algolia - API lain (Insights, Recommend, Analytics,
Dictionaries, Rules, Clear) pakai kunci restricted.

- B:  R search IA -> 200 + marker (kontrol).
- H1: R POST /1/events (Insights click) -> 200 BY DESIGN (events memang
      dikirim pakai Search key). Bukan temuan.
- H2: R POST /1/indexes/{IA}/recommendations -> dicatat apa adanya
      (200/400 = terjangkau, 403 = diblokir). Bukan lead.
- H3: R GET analytics /2/searches?index=IA -> 403. 200 + data = LEAD.
- H4: R GET analytics /2/users/count -> 403. 200 + data = LEAD.
- H5: R search IA pakai filters -> 200 (kontrol search lanjutan).
- H6: R GET /1/dictionaries/{IA}/stopwords -> 403. 200 = LEAD.
- H7: R GET /1/indexes/{IA}/synonyms (list) -> 403. 200 = LEAD.
- H8: R GET /1/indexes/{IA}/rules (list) -> 403. 200 = LEAD.
- H9: R POST /1/indexes/{IA}/clear -> 403. 200 = LEAD (dan akan
      mengosongkan index dummy probe_allowed; bisa dibangun ulang
      pakai setup_owner.py). Sengaja ditaruh TERAKHIR.

Aturan: status saja tidak pernah dihitung. Lead HANYA bila endpoint
admin/analitik balas 200 DAN bodynya membawa data.

Pakai: set -a; source .env; set +a; python3 probe6.py
Butuh di env: OWNER_APP_ID, ATK_KEY.
Tulis results6.json (gitignored). Keluar 0 bila semua sesuai harapan,
2 bila ada yang perlu dicek manual.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

APP_ID = os.environ.get("OWNER_APP_ID", "")
ATK_KEY = os.environ.get("ATK_KEY", "")
ALLOWED = os.environ.get("PROBE_ALLOWED_INDEX", "probe_allowed")
MARK_ALLOW = "ALLOWD7K2Q9"
BASE = "https://%s-dsn.algolia.net/1" % APP_ID
ANALYTICS = "https://analytics.algolia.com/2"

if not APP_ID or not ATK_KEY:
    print("env wajib diisi: OWNER_APP_ID, ATK_KEY (source .env dulu)")
    sys.exit(1)

if APP_ID not in ("V6XQZCPYUM", "N0DCW1S2YD"):
    print("App ID %s bukan app probe yang dikenal, berhenti." % APP_ID)
    sys.exit(1)


def call(method, url, key, body=None):
    req = urllib.request.Request(url,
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


CHECKS = []


def check(cid, desc, method, url, body, expect, marker=None,
          lead_if_200=False, record_only=False):
    status, text = call(method, url, ATK_KEY, body)
    has_marker = (MARK_ALLOW in text) if marker == "allow" else None
    lead = bool(lead_if_200 and status == 200 and len(text) > 20)
    if isinstance(expect, (set, list)):
        ok = record_only or ((status in expect) and not lead)
    else:
        ok = record_only or ((status == expect) and not lead)
    CHECKS.append({"id": cid, "desc": desc, "status": status,
                   "expect": sorted(expect)
                   if isinstance(expect, (set, list)) else expect,
                   "marker": has_marker,
                   "lead": lead, "ok": ok, "body_snip": text[:200]})
    print("%s %-30s %s (harap %s) marker=%s lead=%s %s" % (
        cid, desc, status, expect, has_marker, lead,
        "OK" if ok else "CEK!"))
    time.sleep(0.5)


print("== Fase 6: API lain (kunci restricted) ==")
check("B", "R search IA", "POST",
      "%s/indexes/%s/query" % (BASE, ALLOWED),
      {"params": "query="}, 200, marker="allow")
check("H1", "R kirim event click", "POST",
      "https://insights.algolia.io/1/events",
      {"events": [{"eventType": "click", "eventName": "probe",
                   "index": ALLOWED, "userToken": "probe-user",
                   "objectIDs": ["allow-001"]}]},
      200, record_only=True)
check("H2", "R recommendations IA", "POST",
      "%s/indexes/*/recommendations" % BASE,
      {"requests": [{"indexName": ALLOWED, "model": "related-products",
                     "objectID": "allow-001"}]},
      200, record_only=True)
check("H3", "R analytics searches", "GET",
      "%s/searches?index=%s" % (ANALYTICS, ALLOWED), None, {401, 403},
      lead_if_200=True)
check("H4", "R analytics users count", "GET",
      "%s/users/count" % ANALYTICS, None, {401, 403}, lead_if_200=True)
check("H5", "R search IA + filters", "POST",
      "%s/indexes/%s/query" % (BASE, ALLOWED),
      {"params": "query=&filters=objectID%3Aallow-001"}, 200,
      marker="allow")
check("H6", "R stopwords IA", "GET",
      "%s/dictionaries/%s/stopwords" % (BASE, ALLOWED), None, {403, 404},
      lead_if_200=True)
check("H7", "R list synonyms IA", "GET",
      "%s/indexes/%s/synonyms" % (BASE, ALLOWED), None, {403, 404},
      lead_if_200=True)
check("H8", "R list rules IA", "GET",
      "%s/indexes/%s/rules" % (BASE, ALLOWED), None, {403, 404},
      lead_if_200=True)
check("H9", "R clear index IA", "POST",
      "%s/indexes/%s/clear" % (BASE, ALLOWED), None, 403,
      lead_if_200=True)

bad = [c["id"] for c in CHECKS if not c["ok"]]
print("\n%d/%d sesuai harapan." % (len(CHECKS) - len(bad), len(CHECKS)))
if bad:
    print("Yang perlu dicek manual:", bad)
with open("results6.json", "w") as f:
    json.dump(CHECKS, f, indent=2)
sys.exit(2 if bad else 0)
