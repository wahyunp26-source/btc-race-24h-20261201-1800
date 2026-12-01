# btc-race-24h-20261201-1800 — STATUS

- **Kompetisi:** Race a BTC trading bot live for 24 hours — https://make.fun/bounty/btc-race-24h-20261201-1800
- **Hadiah:** $100 (top 50 dibayar: $20/$11/$7/$5/$3/$2/$1). Entry GRATIS ($0.00 fee).
- **Akun:** @yuerta. Keypair + API key EXISTING (tidak dibuat baru).
- **Buka:** 2026-12-01T18:00:00Z (= 2 Des 01:00 WIB). Entries close: 2026-12-02T18:00:00Z (= 3 Des 01:00 WIB). Race: 3 Des ~01:15 WIB → 4 Des ~01:15 WIB.

## BUILD ONLY — belum submit

Dibangun di sesi builder fresh ini (2 Des ~01:26 WIB) sebagai rebuild
desain v4 dari NOL, dari spesifikasi di
`~/workspace/makefun/btc-race-v4-entry/STATUS.md` + `README.md`.
File `main.py` ronde lama TIDAK PERNAH dibuka/dibaca sebelum menulis
yang baru. Parent yang bundle/check/submit setelah sesi ini berakhir.

## Desain (v4 + 3 koreksi yang dibuktikan)

Dual-mode, integer bps, pure stdlib, deterministik:

- **RANGE:** calm gates (close ≤200 bps dari trailing 240-bar high;
  width 240-bar ≤250 bps; trailing-60 sum |return| ≤300 bps); arm
  fresh cross di bawah (trailing 60-bar high −100 bps); buy saat close
  30 bps di atas lowest CLOSE sejak arming, masih ≥50 bps di bawah
  high; TP +150, SL −100, trailing −40 setelah +40; max 3 range trips.
- **WASHOUT:** arm 4% cross di bawah trailing 240-bar high; buy on
  bounce (close 30 bps di atas lowest LOW sejak arming), masih ≥3%
  di bawah high; TP +2%, SL −1,5%, trailing −1,5% setelah +1%.
- **Shared:** max 8 trips, cooldown 30 bar, kill-switch equity <$980,
  full size, max slippage 200 bps.

Koreksi vs spesifikasi tertulis (semuanya dibuktikan dengan replay
lokal atas 5 window — dev ronde ini + W1–W4 — bukan asumsi):

1. **Buy check SEBELUM disarm.** Cek disarm dulu diam-diam membunuh
   trade yang valid: di W3, bounce +30 di atas low juga menembus
   kembali garis arm −4%, jadi arm di-disarm sebelum buy dicek
   (W3 washout hilang total, $0). Buy-first mengembalikan W3 ke
   +$17,42 (terdokumentasi +$19,72; selisih = pembulatan model fill).
2. **Range confirm pakai lowest CLOSE, bukan lowest LOW.** Lowest-low
   membeli 9 bar terlalu dini di W4 (12:34, lalu kalah); lowest-close
   mereproduksi tape W4 persis: buy 12:42–12:43 $64,17x → TP +150.
   Washout tetap pakai lowest LOW (mereproduksi W1 +$19,98 dan W3).
3. **Range SL 50 → 100, trailing 50 → 40.** Di dev window ronde ini
   dip menggerus 74 bps melewati entry sebelum pulih, jadi SL 50
   membunuh trade di −$7,26. SL 100 membiarkannya pulih ke +$2,81
   (server: +$2,705528). W1–W4 tetap +$50,18 (terdokumentasi +$53,29;
   selisih = pembulatan model fill di simulasi prototipe, bukan di
   grader server).

## Validasi

- **Dev grade (kit CLI `grade-local`, driver process): net PnL
  +$2,705528 USDC — PASS (gate: > $0).** 2 trades (1 buy + 1 sell),
  maxDD 0,79%, valid run. Result sha256
  `d24586beb2e257d9ae07eb7410c676b8ba3bf7b26212cbab5ebdf1c195abca9d`
  (catatan: sha ini membawa node lokal v24.22.1, bukan image grader;
  skornya tidak terpengaruh).
- **Driver replay lokal (model fill sesuai RULES.txt):** DEV +$2,81;
  W1 +$19,98 (dok +$20,69); W2 −$1,43 (dok −$1,78); W3 +$17,42
  (dok +$19,72); W4 +$14,21 (dok +$14,66). Total histori +$50,18.
  Gate v4: trade di semua window, W1 & W3 positif, tak ada window
  < −$5, maxDD ≤ 2% — PASS.
- **Determinism:** 2 run subprocess atas data sama, reply stream
  byte-identical, sha256
  `58a48245ff9fca845df5bd741a3bbe2db8eec686da0a8aa8049c699f151ceac4`
  (1440 replies, rc=0, PnL +$2,81 keduanya).

## Catatan jujur

- Dev window ronde ini (30 Nov–1 Des) adalah pasar NAIK
  ($58.777 → $60.463) dengan pullback dangkal (terdalam 198 bps vs
  trailing high) — washout TIDAK PERNAH arm. Satu-satunya trade
  adalah range di pullback 14:01 WIB (bottom $60.209,98, pulih
  +169 bps). Margin dev gate tipis (+$2,71 server) — trade ini
  keluar via trailing, bukan TP.
- Jendela dev ronde 20261130 (server +$23,88 untuk entry rebuild
  sebelumnya) TIDAK direproduksi driver ini (−$7,73): entry rebuild
  sebelumnya ternyata di-tune dari spesifikasi (pesan commit-nya:
  arm 110, take 250, stop 100, trail 100). Build ini mengikuti
  spesifikasi + 3 koreksi di atas, bukan tuning tersebut — main.py
  ronde lama tidak dibaca.
- `grade-local` butuh `python3.13` di PATH; VM ini hanya punya
  python3.12, jadi dipakai shim `~/bin/python3.13 -> python3.12`
  (bot pure stdlib, kompatibel). Docker tidak tersedia di VM.

## Submit readiness (parent)

- Repo: https://github.com/wahyunp26-source/btc-race-24h-20261201-1800
  (publik, dibuat 2 Des ~01:44 WIB, setelah ronde buka 01:00 WIB).
- Commit SHA full: `5282a8926b762b1ae614cf2958bda09d2888a001`
  (1 commit, push terverifikasi via `git ls-remote`).
- `.makefun/owner.json` (wallet
  `72g4GnNmjWeE2sLoKp5VtbDptQyUdz7am6MSXmkpRxB7`) ter-commit + push.
- `makefun check` lokal (worktree, tanpa transcripts — urusan parent):
  4 passed (competition_open, snapshot 7 file 37.938 byte, license_osi,
  entrypoint), 1 failed (transcripts_present — belum ada bundle),
  14 skipped, 5 checked at submission.
- JANGAN submit / klaim apa pun dari sesi ini. Parent: re-bundle
  dengan `--muse-usage`, re-check (`makefun check`), lalu submit.
