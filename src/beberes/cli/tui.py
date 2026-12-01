"""TUI interaktif `beberes tui` (Textual).

Alur: pilih berkas -> Periksa (temuan + kelompok perbaikan) -> centang
grup yang diterapkan -> Bersihkan & simpan (file baru + audit log).
Semua teks user lewat i18n.t(); logika inti tetap di modul core.
"""

import asyncio
from pathlib import Path

from rich.text import Text
from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import (
    Button,
    Checkbox,
    DataTable,
    Footer,
    Input,
    LoadingIndicator,
    Static,
)

from ..detectors import jalankan as deteksi_semua
from ..fixers import usulkan_semua
from ..i18n import t
from ..io import baca_berkas, nama_unik, simpan
from ..perbaikan import filter_grup, grup_perbaikan
from ..profiling import profil_lbr
from ..report import terapkan, tulis_audit
from ..rules import periksa as periksa_aturan

TEAL = "#0d9488"
MAKS_BARIS_TEMUAN = 500


def _proses_berkas(path: Path, aturan) -> list[dict]:
    """Baca -> profil -> deteksi -> usulkan, per lembar."""
    hasil = []
    for lembar in baca_berkas(path):
        profil = profil_lbr(lembar)
        temuan = deteksi_semua(lembar, profil)
        if aturan is not None:
            temuan.extend(periksa_aturan(lembar, aturan))
        perbaikan = usulkan_semua(temuan, lembar)
        hasil.append({
            "lembar": lembar,
            "temuan": temuan,
            "perbaikan": perbaikan,
            "grup": grup_perbaikan(perbaikan),
        })
    return hasil


def _simpan_hasil(
    berkas: Path, hasil: list[dict], aktif_per_sheet: list[set[str]]
) -> tuple[Path, int, Path | None]:
    """Terapkan grup terpilih, simpan file baru + audit. Jalan di thread."""
    lembar_baru = []
    semua_perubahan = []
    for i, item in enumerate(hasil):
        subset = filter_grup(item["perbaikan"], aktif_per_sheet[i])
        baru, perubahan = terapkan(item["lembar"], subset)
        lembar_baru.append(baru)
        semua_perubahan.extend(perubahan)

    suf = ".csv" if berkas.suffix.lower() == ".csv" else ".xlsx"
    if len(lembar_baru) > 1:
        suf = ".xlsx"
    keluar = nama_unik(berkas.parent, f"{berkas.stem}_bersih{suf}")
    simpan(lembar_baru, keluar)

    audit = None
    if semua_perubahan:
        audit = keluar.parent / (keluar.stem + ".audit.jsonl")
        tulis_audit(audit, semua_perubahan)
    return keluar, len(semua_perubahan), audit


class BeberesTUI(App):
    """Aplikasi TUI utama."""

    CSS = """
    #judul { padding: 0 2; height: auto; }
    #baris-berkas { height: auto; padding: 1 2; align: center middle; }
    #baris-berkas Input { width: 1fr; }
    #baris-berkas Button { margin-left: 1; }
    #status-baris { height: auto; padding: 0 2 1 2; align: left middle; }
    #status { color: $text-muted; }
    #proses { display: none; width: 1; color: $primary; }
    #temuan { display: none; height: 10; margin: 0 2; }
    #judul-grup, #grup { display: none; }
    #judul-grup {
        padding: 1 2 0 2; height: auto; color: $text-muted;
    }
    #grup {
        border: round #334155; margin: 0 2 1 2; padding: 0 1;
        height: 1fr;
    }
    #grup Checkbox { margin: 0 1; }
    """

    BINDINGS = [("q", "quit", "Keluar | Quit")]

    def __init__(self, berkas: Path | None = None, aturan=None) -> None:
        super().__init__()
        self._berkas_awal = berkas
        self._aturan = aturan
        self._berkas: Path | None = None
        self._hasil: list[dict] = []
        self._peta: dict[str, tuple[int, str]] = {}

    def compose(self) -> ComposeResult:
        yield Static(Text.assemble(
            (t("tui_judul"), f"bold {TEAL}"),
            ("  ", ""),
            (t("tui_subjudul"), "dim"),
        ), id="judul")
        with Horizontal(id="baris-berkas"):
            yield Input(placeholder=t("tui_berkas"), id="berkas")
            yield Button(t("tui_periksa"), id="periksa", variant="primary")
            yield Button(
                t("tui_bersihkan"), id="bersihkan", variant="success",
                disabled=True,
            )
        with Horizontal(id="status-baris"):
            yield LoadingIndicator(id="proses")
            yield Static("", id="status")
        yield DataTable(id="temuan", zebra_stripes=True, cursor_type="row")
        yield Static(t("tui_pilih"), id="judul-grup")
        with VerticalScroll(id="grup"):
            pass
        yield Footer()

    def on_mount(self) -> None:
        tabel = self.query_one("#temuan", DataTable)
        tabel.add_columns(
            t("sheet"), t("kode"), t("kolom"), t("tingkat"),
            t("pesan"), t("contoh"),
        )
        if self._berkas_awal is not None:
            self.query_one("#berkas", Input).value = str(self._berkas_awal)
            self._jalankan_periksa()

    # -- aksi ---------------------------------------------------------

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "berkas":
            self._jalankan_periksa()

    def _set_status(self, pesan: str | Text) -> None:
        self.query_one("#status", Static).update(pesan)

    def _set_sibuk(self, sibuk: bool) -> None:
        self.query_one("#periksa", Button).disabled = sibuk
        self.query_one("#bersihkan", Button).disabled = sibuk or not self._hasil
        self.query_one("#proses", LoadingIndicator).display = sibuk

    # -- periksa ------------------------------------------------------

    def _jalankan_periksa(self) -> None:
        mentah = self.query_one("#berkas", Input).value.strip().strip('"')
        if not mentah:
            self._set_status(t("berkas_tidak_ada", berkas="-"))
            return
        self._berkas = Path(mentah)
        self._kerja_periksa()

    @work
    async def _kerja_periksa(self) -> None:
        self._set_sibuk(True)
        self._set_status(t("tui_sedang"))
        try:
            if not self._berkas or not self._berkas.exists():
                raise FileNotFoundError(str(self._berkas))
            hasil = await asyncio.to_thread(
                _proses_berkas, self._berkas, self._aturan
            )
        except Exception as e:  # tampilkan error apapun ke user
            self._set_status(Text(t("tui_gagal", detail=e), style="red"))
            self._set_sibuk(False)
            return
        self._tampil(hasil)
        self._set_sibuk(False)

    def _tampil(self, hasil: list[dict]) -> None:
        self._hasil = hasil
        self._peta = {}

        tabel = self.query_one("#temuan", DataTable)
        tabel.clear()
        total = error = peringatan = info = 0
        for item in hasil:
            for tm in item["temuan"]:
                total += 1
                if tm.tingkat == "error":
                    error += 1
                elif tm.tingkat == "peringatan":
                    peringatan += 1
                else:
                    info += 1
                if tabel.row_count < MAKS_BARIS_TEMUAN:
                    tabel.add_row(
                        item["lembar"].nama,
                        tm.kode,
                        tm.kolom,
                        tm.tingkat,
                        tm.pesan,
                        ", ".join(str(c) for c in tm.contoh[:3]),
                    )

        wadah = self.query_one("#grup", VerticalScroll)
        for anak in list(wadah.children):
            anak.remove()
        for idx, item in enumerate(hasil):
            for n, g in enumerate(item["grup"]):
                contoh = "; ".join(
                    f"{c['lama']!r}→{c['baru']!r}" for c in g["contoh"]
                )
                label = t(
                    "tui_grup_label",
                    sheet=item["lembar"].nama, kode=g["kode"],
                    kolom=g["kolom"], aturan=g["aturan"], n=g["jumlah"],
                )
                label += f" · {t('tui_aman') if g['aman'] else t('tui_konfirmasi')}"
                if contoh:
                    label += f" · {t('tui_contoh', contoh=contoh)}"
                cid = f"g-{idx}-{n}"
                wadah.mount(Checkbox(label, id=cid, value=g["aman"]))
                self._peta[cid] = (idx, g["kunci"])

        ada_grup = any(item["grup"] for item in hasil)
        self.query_one("#temuan").display = total > 0
        self.query_one("#judul-grup").display = ada_grup
        self.query_one("#grup").display = ada_grup
        if total == 0:
            self._set_status(t("tidak_ada_temuan"))
        else:
            self._set_status(t(
                "temuan_ringkas", total=total, error=error,
                peringatan=peringatan, info=info,
            ))
        self._set_sibuk(False)

    # -- bersihkan -----------------------------------------------------

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "periksa":
            self._jalankan_periksa()
        elif event.button.id == "bersihkan":
            self._jalankan_bersihkan()

    def _jalankan_bersihkan(self) -> None:
        if not self._hasil or self._berkas is None:
            self._set_status(t("tui_kosong"))
            return
        aktif = [set() for _ in self._hasil]
        for cb in self.query(Checkbox):
            if cb.value and cb.id in self._peta:
                idx, kunci = self._peta[cb.id]
                aktif[idx].add(kunci)
        if not any(aktif):
            self._set_status(t("tui_tidak_dipilih"))
            return
        self._kerja_bersihkan(aktif)

    @work
    async def _kerja_bersihkan(self, aktif: list[set[str]]) -> None:
        self._set_sibuk(True)
        self._set_status(t("tui_sedang"))
        try:
            keluar, n, audit = await asyncio.to_thread(
                _simpan_hasil, self._berkas, self._hasil, aktif
            )
        except Exception as e:
            self._set_status(Text(t("tui_gagal", detail=e), style="red"))
            self._set_sibuk(False)
            return
        pesan = t("diterapkan", n=n, keluar=keluar)
        if audit is not None:
            pesan += f"\n{t('audit_tersimpan', path=audit)}"
        self._set_status(pesan)
        self._set_sibuk(False)


def jalankan(berkas: Path | None, aturan=None) -> None:
    """Jalankan aplikasi TUI (dipanggil perintah `beberes tui`)."""
    BeberesTUI(berkas=berkas, aturan=aturan).run()
