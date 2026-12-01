"""Output terminal berwarna via Rich untuk perintah CLI.

Semua teks lewat i18n.t(); modul ini hanya mengatur warna/tabel.
Laporan .md tetap memakai buat_baris() (teks polos).
"""

from collections import Counter

from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ..i18n import t
from ..model import Temuan
from ..profiling import hitung_skor

WARNA_TINGKAT = {"error": "red", "peringatan": "yellow", "info": "cyan"}
MAKS_BARIS_TEMUAN = 50


def _tabel_temuan(temuan: list[Temuan]) -> Table:
    tabel = Table(
        title=t("per_kolom"), show_header=True, header_style="bold",
        expand=True,
    )
    tabel.add_column(t("kolom"))
    tabel.add_column(t("kode"))
    tabel.add_column(t("tingkat"))
    tabel.add_column(t("pesan"))
    tabel.add_column(t("contoh"), overflow="fold")
    for tm in temuan[:MAKS_BARIS_TEMUAN]:
        contoh = ", ".join(str(c) for c in tm.contoh[:3])
        tabel.add_row(
            tm.kolom,
            tm.kode,
            Text(tm.tingkat, style=WARNA_TINGKAT.get(tm.tingkat, "white")),
            tm.pesan,
            contoh,
        )
    sisa = len(temuan) - MAKS_BARIS_TEMUAN
    if sisa > 0:
        tabel.add_row("", "", "", t("lagi", n=sisa), "")
    return tabel


def _ringkasan_kolom(temuan: list[Temuan]) -> Table:
    """Ringkasan masalah per kolom: 'kolom -> KODE x n, ...'."""
    per_kolom: dict[str, Counter] = {}
    for tm in temuan:
        n = len(tm.sel) or len(tm.baris)
        if n:
            per_kolom.setdefault(tm.kolom, Counter())[tm.kode] += n
    tabel = Table.grid(padding=(0, 1))
    tabel.add_column(style="bold")
    tabel.add_column()
    for kolom, hitung in per_kolom.items():
        detail = ", ".join(f"{kode} x{n}" for kode, n in hitung.most_common())
        tabel.add_row(kolom, detail)
    return tabel


def cetak_ringkasan(
    berkas: str,
    hasil,
    skor_sesudah: list[float] | None = None,
    console: Console | None = None,
) -> None:
    """Cetak ringkasan per sheet: panel skor + tabel temuan."""
    con = console or Console()
    for i, (lembar, profil, temuan, perbaikan) in enumerate(hasil):
        tingkat = Counter(x.tingkat for x in temuan)
        otomatis = sum(1 for p in perbaikan if p.aman_otomatis)
        skor_sebelum = hitung_skor(profil, temuan)
        skor_sesudah_i = skor_sesudah[i] if skor_sesudah else None

        isi: list = [
            t(
                "laporan_lembar",
                sheet=lembar.nama, baris=len(lembar.baris),
                kolom=len(lembar.header),
            ),
            t(
                "skor_kualitas_pair",
                sebelum=f"{skor_sebelum:.0f}",
                sesudah=f"{skor_sesudah_i:.0f}" if skor_sesudah_i is not None else "-",
            ),
            t(
                "temuan_ringkas",
                total=len(temuan),
                error=tingkat.get("error", 0),
                peringatan=tingkat.get("peringatan", 0),
                info=tingkat.get("info", 0),
            ),
            t(
                "perbaikan_ringkas",
                total=len(perbaikan), otomatis=otomatis,
                konfirmasi=len(perbaikan) - otomatis,
            ),
        ]
        if temuan:
            isi.append(_ringkasan_kolom(temuan))
            isi.append(_tabel_temuan(temuan))
        con.print(
            Panel(
                Group(*isi),
                title=f"{berkas} — {lembar.nama}",
                border_style="#0d9488",
            )
        )
        con.print()
