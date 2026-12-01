# PROGRESS.md — log kerja per sesi

> Catatan ringkas apa yang dikerjakan tiap sesi. Detail teknis tetap di
> commit message, CHANGELOG, dan docs/. File ini untuk melihat laju proyek
> tanpa baca git log.

## 2026-11-26 — v0.5.1 rilis + persiapan user testing

- **v0.5.0 dirilis** ke PyPI (merge dua lini UI: centang per grup + centang per sel, undo, i18n, anti-slop)
- **v0.5.1 dirilis** ke PyPI: `beberes ui` auto-buka browser, file contoh `/contoh.xlsx`, `install.bat` Windows, `python -m beberes`, favicon/ikon teal (mark-c) di UI + README
- **README** diperprofesionalisasi: logo center + badge PyPI/Python/License/CI
- **Skill anti-slop** dipasang global (`~/.config/devin/skills/`); audit UI 12 temuan diperbaiki
- **Skill icon-designer** dipasang; mark-c jadi ikon resmi
- **User testing disiapkan**: form Google (12 pertanyaan, docs/05), draft LinkedIn/Threads di `draft-linkedin-threads.txt` (lokal, gitignored) — menunggu diposting user
- **Exe PyInstaller POC berhasil**: `dist/beberes-ui.exe` (27MB) jalan end-to-end
  (index, favicon, contoh.xlsx, /api/periksa semua 200). Perlu `--add-data`
  untuk `ui/` + `data/` dan resolver `sys._MEIPASS` di `ui/app.py` +
  `validators/wilayah.py`. Build: `scripts/build_exe.bat`
- **v0.5.2 dirilis**: PyPI 0.5.2 + GitHub Release dengan `beberes-ui.exe`
  (user awam bisa download tanpa install Python)
- **CI exe jalan** (`.github/workflows/exe.yml`): tag `v*` auto-build +
  attach exe ke GitHub Release; `workflow_dispatch` upload artifact.
  Tervalidasi via dispatch manual (artifact 18MB, 1m15s)

## 2026-12-01 — TUI + output Rich

- **`beberes tui`** (Textual): TUI interaktif — input/argumen berkas, tabel temuan, centang kelompok perbaikan (grup ambigu default mati), "Bersihkan & simpan" -> `<nama>_bersih` + `.audit.jsonl`. Desain minimal: tanpa header, spinner loading, panel tersembunyi sampai ada hasil (D-016)
- **Output CLI Rich**: `periksa`/`bersihkan` kini panel + tabel berwarna (skor, ringkasan per kolom, detail temuan); `laporan.md` tetap teks polos
- **Refactor**: `kunci_grup`/`grup_perbaikan`/`filter_grup` -> `beberes/perbaikan.py`; `nama_unik` -> `beberes/io` (dipakai UI web + TUI)
- **Dependensi baru**: `rich`, `textual`
- **Verifikasi**: ruff bersih, 124 test pass (termasuk smoke `tui --help`); TUI diuji headless via `run_test()` end-to-end
- Sudah dicatat: CHANGELOG [Unreleased], ROADMAP bagian "v0.6: TUI + polish (kandidat)", D-016 di docs/06

## Berikutnya

- User testing nyata tetap blocker v1.0 (form Google + draft sosmed menunggu diposting)
- Kandidat v0.6: partial undo by kode/sel, pywebview untuk exe (D-014), build exe macOS/Linux, tes TUI dengan user
- Level desa/kelurahan wilayah (83rb) masih backlog
