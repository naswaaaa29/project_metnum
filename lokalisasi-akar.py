from dataclasses import dataclass
from typing import List, Optional, Tuple

from input import (
    ParserError,
    PersamaanInput,
    parse_persamaan,
)


@dataclass
class SelangAkar:
    """Menyimpan satu selang hasil lokalisasi beserta tebakan awal untuk 5 metode."""
    a: float
    b: float
    fa: float
    fb: float
    tepat: bool = False  # True jika f(a) == 0 secara numerik

    @property
    def x0(self) -> float:
        """Tebakan awal tunggal (titik tengah) untuk Newton-Raphson & Iterasi Titik Tetap."""
        return (self.a + self.b) / 2.0

    @property
    def tebakan_secant(self) -> Tuple[float, float]:
        """Pasangan tebakan awal (x0, x1) untuk metode Secant / Talibusur."""
        return (self.a, self.b)


def lokalisasi_akar(
    p: PersamaanInput,
    x_min: float = -10.0,
    x_max: float = 10.0,
    step: float = 0.5,
    toleransi_nol: float = 1e-12,
) -> Tuple[List[SelangAkar], List[Tuple], bool, str]:
    """
    Mencari semua selang [a, b] yang mengandung akar real dari f(x) = 0
    menggunakan metode tabulasi (incremental search).

    Mengembalikan:
      (daftar_selang, tabel_tabulasi, status_ditemukan, pesan)
    Format setiap baris tabel:
      (no, x, f(x), keterangan)
    """
    if x_min >= x_max:
        return [], [], False, "Batas bawah (x_min) harus lebih kecil dari batas atas (x_max)."
    if step <= 0:
        return [], [], False, "Ukuran langkah (step) harus lebih besar dari 0."

    daftar_selang: List[SelangAkar] = []
    tabel: List[Tuple] = []

    x_lama: Optional[float] = None
    f_lama: Optional[float] = None

    x_sekarang = x_min
    no = 1

    while x_sekarang <= x_max + 1e-12:
        x_val = round(min(x_sekarang, x_max), 10)
        keterangan = "-"

        try:
            f_val = p.f(x_val)
        except ArithmeticError:
            tabel.append((no, x_val, None, "Tidak terdefinisi"))
            x_lama = None
            f_lama = None
            x_sekarang += step
            no += 1
            continue

        if abs(f_val) <= toleransi_nol:
            keterangan = "Akar eksak"
            if not daftar_selang or abs(daftar_selang[-1].a - x_val) > step * 0.5:
                daftar_selang.append(
                    SelangAkar(a=x_val, b=x_val, fa=f_val, fb=f_val, tepat=True)
                )
        elif f_lama is not None and x_lama is not None and (f_lama * f_val < 0):
            keterangan = f"Ubah tanda [{x_lama:.4g}, {x_val:.4g}]"
            daftar_selang.append(
                SelangAkar(a=x_lama, b=x_val, fa=f_lama, fb=f_val)
            )

        tabel.append((no, x_val, f_val, keterangan))
        x_lama = x_val
        f_lama = f_val

        if x_val >= x_max:
            break
        x_sekarang += step
        no += 1

    if daftar_selang:
        return (
            daftar_selang,
            tabel,
            True,
            f"Ditemukan {len(daftar_selang)} selang/titik akar pada [{x_min}, {x_max}] dengan step {step}.",
        )
    return (
        [],
        tabel,
        False,
        f"Tidak ditemukan perubahan tanda pada [{x_min}, {x_max}] dengan step {step}. "
        "Coba perlebar rentang atau perkecil step.",
    )


def cetak_tabel(tabel: List[Tuple]) -> None:
    kepala = ("No", "x", "f(x)", "Keterangan")
    lebar = (4, 12, 16, 26)
    header_str = " ".join(f"{k:>{w}}" for k, w in zip(kepala, lebar))
    print(header_str)
    print("-" * len(header_str))

    for no, x_val, f_val, ket in tabel:
        fx_str = f"{f_val:.6e}" if f_val is not None else "NaN/Error"
        print(
            f"{no:>{lebar[0]}} "
            f"{x_val:>{lebar[1]}.6f} "
            f"{fx_str:>{lebar[2]}} "
            f"{ket:>{lebar[3]}}"
        )


def cetak_daftar_selang(daftar_selang: List[SelangAkar]) -> None:
    print("\n--- Ringkasan Selang / Tebakan Awal ---")
    for idx, s in enumerate(daftar_selang, start=1):
        if s.tepat:
            print(f"  [{idx}] Akar eksak: x = {s.a:.8f} (f(x) = {s.fa:.3e})")
        else:
            print(
                f"  [{idx}] Selang [{s.a:.6g}, {s.b:.6g}] | "
                f"Tebakan awal x0 = {s.x0:.6g} | "
                f"f(a) = {s.fa:.3e}, f(b) = {s.fb:.3e}"
            )


def baca_angka(pesan: str, default: Optional[float] = None) -> float:
    while True:
        s = input(pesan).strip()
        if not s and default is not None:
            return default
        try:
            return float(s)
        except ValueError:
            print("  Input harus berupa angka (gunakan titik untuk desimal).")


def menu_lokalisasi_akar() -> None:
    print("\n=== LOKALISASI AKAR (METODE TABULASI) ===")
    print("Gunakan x sebagai variabel. Contoh: e^x - 5x = 0 atau x^3 - 2x - 5")

    while True:
        try:
            p = parse_persamaan(input("\nf(x) = "))
            print(f"  {p}")
            break
        except ParserError as err:
            print(f"  Persamaan tidak valid: {err}")

    x_min = baca_angka("Batas bawah x_min (default -10) : ", default=-10.0)
    x_max = baca_angka("Batas atas  x_max (default  10) : ", default=10.0)
    step = baca_angka("Lebar langkah step (default 0.5): ", default=0.5)

    daftar_selang, tabel, ditemukan, pesan = lokalisasi_akar(
        p=p,
        x_min=x_min,
        x_max=x_max,
        step=step,
    )

    if tabel:
        print()
        cetak_tabel(tabel)
        print()

    print(pesan)
    if ditemukan:
        cetak_daftar_selang(daftar_selang)


if __name__ == "__main__":
    while True:
        menu_lokalisasi_akar()
        if input("\nLokalisasi persamaan lain? (y/n): ").strip().lower() != "y":
            break