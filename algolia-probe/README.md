# Probe Algolia — API key ACL + team member — 2 Des 2026

## Target dan scope (terverifikasi live, login HackerOne 2 Des 07:31 WIB)
- Program Algolia di HackerOne: LIVE, min $100, maks $5.000, avg $100.
- Scope terverifikasi, keempat aset In scope + Bounty Eligible + maks Critical:
  www.algolia.com, dashboard.algolia.com, *.algolianet.com, *.algolia.net.
- Signal Requirement 0.0+ — hacker di bawah itu pakai trial report (3 total, bersama
  semua program Signal). Koreksi atas deep dive 2 Des yang bilang tanpa Signal.
- Aturan program: DO NOT use automated scanning tools. Hanya akun sendiri.
  Working PoC wajib. AI boleh hanya dengan human review.

## Akun (milik sendiri, paket Free, tanpa kartu)
- Owner: badutaja13+algolia-owner@gmail.com — app "My First Application",
  App ID `V6XQZCPYUM`.
- Attacker: badutaja13+algolia-test@gmail.com — app "My First Application",
  App ID `N0DCW1S2YD`. Login akun 2 tersimpan di Secure Vault.
- Free plan: 10K search req/bulan, 50K records, 5K recommend, 1 app, 20 index max.

## Kelas yang diuji (yang pernah dibayar program ini)
- #118925 $1.000: key satu index berlaku buat semua index.
- #156520 $400: team member Search di satu index bisa pakai signature dari
  dashboard source ke /1/admin/listIndexes dan /1/admin/userlogs, bocor semua
  index + log. Akses tetap jalan sesudah member dihapus dan sesudah admin key
  diregenerate.
- #99969 $200: akses terbatas bisa rename index.
- Jadi yang diuji: ACL API key, index restriction, team member lifecycle,
  secured key, restore deleted key.

## File
- `setup_owner.py` — owner bikin 2 index + data dummy + restricted key.
- `probe.py` — jalanin matriks uji lawan app owner, pakai key terbatas.
- `matrix.md` — matriks role x objek, ekspektasi tiap sel.
- `dummy_data.json` — data dummy dua index, marker unik beda tiap index.

## Cara jalan (di codespace)
1. Isi env (jangan pernah commit kunci):
   `OWNER_APP_ID`, `OWNER_ADMIN_KEY`, `ATK_KEY` (restricted key dari setup),
   `OWNER_SEARCH_KEY` (opsional, buat baseline).
2. Setup owner (sekali): `set -a; source .env; set +a; python3 setup_owner.py` —
   skrip baca env, bukan file .env langsung, jadi harus di-source dulu.
   Catat restricted key yang dicetak, simpan sebagai `ATK_KEY`.
3. Undang attacker sebagai team member dari dashboard owner (langkah manual,
   UI dashboard — tidak ada API publik buat invite). Hak paling rendah,
   batasi ke 1 index kalau dashboard Free ngasih opsi itu. Kalau Free tidak
   punya Team Advanced Permissions, catat itu sebagai temuan setup, bukan bug.
4. Jalanin probe: `set -a; source .env; set +a; python3 probe.py` — hasil ke `results.json`.
5. Tiap klaim bypass wajib beda body, bukan cuma status code (Layer 7).
   Marker unik 8+ karakter, cek baseline dulu.

## Yang belum bisa disiapkan sekarang
- `OWNER_ADMIN_KEY` belum ada di tangan — login akun 1 tidak tersimpan
  (kata sandinya dibuat browser pas daftar dan tidak kesimpan). Buat ambil
  Admin key owner, akun 1 harus reset kata sandi lewat email dulu, terus
  browser baca API Keys di dashboard.
- Invite team member + cek Team Advanced Permissions itu langkah dashboard,
  bukan API — jalanin lewat browser HP.

## Gerbang sebelum klaim apa pun
- Tidak ada temuan disebut terverifikasi sebelum PoC lolos 2x dari sesi bersih.
- Dual-review buta sebelum filing. Filing $0, nunggu kata user.
- Satu laporan Informative/NA makan 1 trial report — jangan file sebelum
  bukti kuat.
