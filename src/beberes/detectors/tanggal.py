"""Detector TGL001/002/003: format tanggal campur, ambigu, mustahil."""

from ..io import Lembar
from ..model import Temuan
from ..profiling.profiler import Profil
from ..profiling.tipe import (
    FORMAT_TANGGAL_AMBIGU,
    apakah_tanggal_ambigu,
    deteksi_format_tanggal,
    parse_tanggal,
)
from .umum import iter_sel

_TIPE_KOLOM = {"tanggal", "campuran"}


def _sel(n, c, v, asumsi_ddmm=False):
    s = {"baris_excel": n, "kolom_idx": c, "nilai": v}
    if asumsi_ddmm:
        s["asumsi_ddmm"] = True
    return s


def deteksi(lembar: Lembar, profil: Profil) -> list[Temuan]:
    hasil = []
    for c, k in enumerate(profil.kolom):
        if k.tipe_utama not in _TIPE_KOLOM:
            continue
        nama = lembar.header[c] if c < len(lembar.header) else f"kolom_{c + 1}"
        format_ditemukan = set()
        entri, ambigu, mustahil = [], [], []
        for ci, nilai, no_excel in iter_sel(lembar):
            if ci != c or not isinstance(nilai, str):
                continue
            teks = nilai.strip()
            fmt = deteksi_format_tanggal(teks)
            if fmt is None:
                mustahil.append((no_excel, nilai))
                continue
            format_ditemukan.add(fmt)
            amb = fmt in FORMAT_TANGGAL_AMBIGU and apakah_tanggal_ambigu(teks)
            entri.append((no_excel, nilai, fmt, amb))
            if amb:
                ambigu.append((no_excel, nilai))

        # Konvensi kolom terbukti dd/mm kalau ada tanggal "pasti" (hari>12
        # mustahil jadi bulan). Sel ambigu yang konsisten tidak lagi
        # dianggap ambigu — tapi tetap ditandai asumsi_ddmm untuk audit.
        konvensi_ddmm = any(
            fmt in FORMAT_TANGGAL_AMBIGU
            and (tgl := parse_tanggal(v.strip())) is not None
            and (tgl.day > 12 or tgl.month > 12)
            for _, v, fmt, _ in entri
        )

        if len(format_ditemukan) > 1 or (konvensi_ddmm and ambigu):
            campur = len(format_ditemukan) > 1
            hasil.append(Temuan(
                kode="TGL001", kolom=nama, tingkat="peringatan",
                pesan=(
                    f"{len(format_ditemukan)} format tanggal berbeda dalam satu kolom"
                    if campur else
                    "Normalisasi tanggal ke format ISO (konvensi dd/mm)"
                ),
                baris=[n for n, _, _, _ in entri],
                contoh=sorted(format_ditemukan),
                sel=[_sel(n, c, v, konvensi_ddmm and amb) for n, v, _, amb in entri],
            ))
        sisa_ambigu = [a for a in ambigu if not konvensi_ddmm]
        if sisa_ambigu:
            hasil.append(Temuan(
                kode="TGL002", kolom=nama, tingkat="peringatan",
                pesan="Tanggal ambigu (dd/mm vs mm/dd) — butuh konfirmasi",
                baris=[n for n, _ in sisa_ambigu],
                contoh=[v for _, v in sisa_ambigu[:3]],
                sel=[{"baris_excel": n, "kolom_idx": c, "nilai": v} for n, v in sisa_ambigu],
            ))
        if mustahil:
            hasil.append(Temuan(
                kode="TGL003", kolom=nama, tingkat="error",
                pesan="Nilai tidak bisa dibaca sebagai tanggal",
                baris=[n for n, _ in mustahil],
                contoh=[v for _, v in mustahil[:3]],
                sel=[{"baris_excel": n, "kolom_idx": c, "nilai": v} for n, v in mustahil],
            ))
    return hasil
