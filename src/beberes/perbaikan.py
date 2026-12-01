"""Pengelompokan Perbaikan: kunci grup, ringkasan, dan penyaringan.

Dipakai bersama oleh UI web dan TUI: user mencentang/memilih kelompok
perbaikan, lalu hanya kelompok terpilih yang diterapkan (D-009).
"""

from .model import Perbaikan


def kunci_grup(p: Perbaikan) -> str:
    """Kunci unik satu grup perbaikan (kode+kolom+aturan+tingkat aman)."""
    return f"{p.kode}|{p.kolom}|{p.aturan}|{int(p.aman_otomatis)}"


def grup_perbaikan(perbaikan: list[Perbaikan]) -> list[dict]:
    """Kelompokkan Perbaikan per kunci; ringkas untuk UI (maks 3 contoh)."""
    grup: dict[str, dict] = {}
    for p in perbaikan:
        k = kunci_grup(p)
        g = grup.setdefault(k, {
            "kunci": k, "kode": p.kode, "kolom": p.kolom, "aturan": p.aturan,
            "aman": p.aman_otomatis, "jumlah": 0, "contoh": [],
        })
        g["jumlah"] += 1
        if len(g["contoh"]) < 3:
            g["contoh"].append({"lama": str(p.nilai_lama), "baru": str(p.nilai_baru)})
    return list(grup.values())


def filter_grup(perbaikan: list[Perbaikan], aktif: set[str]) -> list[Perbaikan]:
    """Saring perbaikan: hanya grup yang dicentang user yang diterapkan.

    Mencentang grup aman_otomatis=False berarti konfirmasi eksplisit,
    jadi ditandai aman agar diterapkan (D-009: tetap lewat persetujuan user).
    """
    hasil = []
    for p in perbaikan:
        if kunci_grup(p) in aktif:
            p.aman_otomatis = True
            hasil.append(p)
    return hasil
