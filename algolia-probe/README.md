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

## HASIL AKHIR — probe selesai 2 Des 2026, TIDAK ADA BYPASS, tidak ada yang di-file
- Fase 1 (restricted key, probe.py): 11/11 sesuai harapan. Ditolak 403 di
  semua yang harusnya ditolak.
- Fase 2 (team member, probe2.py): tidak ada regresi #156520 — listIndexes
  dan logs 403. Kunci member ternyata Search-only, hak dashboard tidak
  diterjemahkan ke ACL kunci. Free tidak punya Team Advanced Permissions,
  member dapat 9 hak bawaan + All Indices (perilaku Free, bukan temuan).
- Lifecycle: member dihapus -> TEAM_KEY mati 403. Admin key diregenerasi ->
  lama 403, baru 200. ATK_KEY tetap 200 sesudah regenerate.
- Fase 3 (secured keys, probe3.py): 5/5. Pelebaran batas gagal 403, kunci
  dipalsukan ditolak 403. Run pertama tidak sah (generator salah), run
  ulang pakai algoritma resmi yang sah.
- Fase 4/4b/4c (manajemen kunci, A/B tests): kunci restricted bisa baca
  detail kuncinya SENDIRI (introspeksi, bukan bocor); baca kunci admin/
  member 403. List A/B tests balas 200 tapi daftar kosong buat restricted.
- Fase 6 (API lain, probe6.py): 10/10. Analytics ditolak 401, clear index
  403, events 200 by design di host insights.
- Fase 5 (dashboard web sebagai attacker bukan member): keempat URL app
  owner ditolak/dialihkan/dibatasi ke app sendiri/404. Tidak ada data
  owner yang terbuka. Catatan: halaman API Keys beralih diam-diam ke app
  attacker sambil applicationId owner tetap di URL — tanpa pesan tolak,
  tapi tanpa kunci owner yang terlihat.
- ATK_KEY kedaluwarsa ~3 Des 08:51 WIB. .env cuma ada di codespace,
  jangan pernah commit.

## GALIAN LANJUTAN — 2 Des 2026 malam (sesudah verdict di atas)
- Fase 7 (unretrievableAttributes, probe7.py): 5/5. Field `secret` yang
  ditandai unretrievable tidak bocor ke kunci restricted, lewat search
  biasa maupun minta langsung, browse ditolak 403. Run pertama tidak sah
  (record belum terindeks, kontrol owner gagal) — run ulang pakai gerbang
  indeksasi, baru sah. Cleanup: record dihapus, settings dikembalikan.
- Fase 9 (secured key validUntil, probe9.py + probe9b.py): LEAD
  TERKONFIRMASI DUA JALUR. Secured key dari kunci ADMIN dengan validUntil
  kedaluwarsa tetap jalan 200 + marker (3 varian, termasuk validUntil
  2020 dan tanpa batas index); second pass independen openssl + curl
  juga 200 + marker. Sementara SK dari kunci restricted ditolak 400,
  pesan server: "validUntil parameter expired". Dok resmi: validUntil =
  "automatically expire", SK bisa dari main key mana pun. Kontra: helper
  client Java bilang tidak boleh pakai Admin sebagai parent — tapi itu
  batas client, server tetap terima. Vonis: perilaku nyata, severity
  borderline Medium/Low (penyerang harus sudah pegang SK yang diterbitkan
  sah, dampak cuma search). KEPUTUSAN USER 2 Des 18:27 WIB: TAHAN DULU,
  JANGAN FILE. Tidak ada laporan yang di-file, tidak ada trial report
  yang terpakai.
- Fase 8 (stored XSS dashboard, 2 Des 18:40 WIB): NEGATIF. Payload
  `<img src=x onerror=alert(1)>` di field title tampil sebagai teks
  biasa (escaped) di daftar Browse maupun tampilan detail record — tidak
  ada alert di tahap mana pun. Record payload sudah dihapus.
- Fase 10 (filters di SK-admin, probe10.py, 2 Des 18:50 WIB): LEAD
  TERKONFIRMASI DUA JALUR 19:03 WIB. SK-admin dengan filters=
  owner:user_42 balas 200 dan record user_99 ikut kelihatan — filter
  TIDAK ditegakkan buat SK dari admin. Kontrol SK-R menegakkan filter
  dengan benar. Second pass openssl/curl: HTTP 200, kedua marker
  ketemu. F3: SK-admin filter + kedaluwarsa juga 200 + kedua marker.
  Cleanup selesai. Vonis: baca data user lain, Medium masuk akal
  (kelas sama dengan #156520 $400), Low masih mungkin, Informative
  kecil. Keputusan file di user (temuan berubah materiil dari yang
  ditahan 18:27 WIB).
- Status akhir: tidak ada yang di-file. Lead Fase 9/10 tersimpan buat nanti.
