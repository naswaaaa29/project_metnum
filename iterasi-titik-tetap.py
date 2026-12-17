import math
from typing import Callable, List, Optional, Tuple


from input import (
    ParserError,
    PersamaanInput,
    FungsiG,
    parse_persamaan,
    parse_g,
    usulkan_g,
    cek_konvergensi_g,
)


def iterasi_titik_tetap(
    f: Callable[[float], float],
    g: Callable[[float], float],
    dg: Callable[[float], float],
    x0: float,
    toleransi: float = 1e-6,
    maks_iterasi: int = 100,
) -> Tuple[Optional[float], List[Tuple], bool, str]:
    """
    Menjalankan metode Iterasi Titik Tetap: x_{n+1} = g(x_n)

    Mengembalikan:
      (akar, tabel_iterasi, status_konvergen, pesan)
    Format setiap baris tabel:
      (iterasi, x_n, x_{n+1}, g'(x_n), f(x_{n+1}), galat)
    """
    tabel = []
    x_n = x0

    for i in range(1, maks_iterasi + 1):
        try:
            x_baru = g(x_n)
            nilai_dg = abs(dg(x_n))
            fx_baru = f(x_baru)
        except ArithmeticError as err:
            return None, tabel, False, (
                f"Iterasi berhenti di langkah ke-{i} karena galat numerik: {err}\n"
                "Coba pilih bentuk g(x) lain atau tebakan awal x0 yang lebih dekat ke akar."
            )

        # Deteksi divergensi terlalu cepat (nilai meledak)
        if abs(x_baru) > 1e12:
            galat = abs(x_baru - x_n)
            tabel.append((i, x_n, x_baru, nilai_dg, fx_baru, galat))
            return None, tabel, False, (
                f"Iterasi divergen (nilai membesar tak terkendali) pada iterasi ke-{i}."
            )

        galat = abs(x_baru - x_n)
        tabel.append((i, x_n, x_baru, nilai_dg, fx_baru, galat))

        # Kriteria berhenti: galat antar iterasi < toleransi atau |f(x)| < toleransi
        if galat < toleransi or abs(fx_baru) < toleransi:
            return (
                x_baru,
                tabel,
                True,
                f"Konvergen setelah {i} iterasi.",
            )

        x_n = x_baru

    return x_baru, tabel, False, (
        f"Belum mencapai toleransi {toleransi} setelah {maks_iterasi} iterasi."
    )


def cetak_tabel(tabel: List[Tuple]) -> None:
    kepala = ("Iter", "x_n", "x_{n+1} = g(x_n)", "|g'(x_n)|", "f(x_{n+1})", "Galat |dx|")
    lebar = (4, 15, 18, 13, 15, 15)
    header_str = " ".join(f"{k:>{w}}" for k, w in zip(kepala, lebar))
    print(header_str)
    print("-" * len(header_str))

    for baris in tabel:
        i, x_n, x_baru, nilai_dg, fx_baru, galat = baris
        print(
            f"{i:>{lebar[0]}} "
            f"{x_n:>{lebar[1]}.8f} "
            f"{x_baru:>{lebar[2]}.8f} "
            f"{nilai_dg:>{lebar[3]}.6f} "
            f"{fx_baru:>{lebar[4]}.3e} "
            f"{galat:>{lebar[5]}.3e}"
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


def pilih_fungsi_g(p: PersamaanInput, x0: float) -> FungsiG:
    print("\n--- Pemilihan Fungsi Iterasi x = g(x) ---")
    print("1. Masukkan g(x) sendiri secara manual")
    print("2. Gunakan usulan g(x) otomatis dari program")

    while True:
        pilihan = input("Pilih (1/2, default 2): ").strip() or "2"

        if pilihan == "1":
            while True:
                try:
                    teks_g = input("g(x) = ")
                    fg = parse_g(teks_g)
                    print(f"  {fg}")
                    if cek_konvergensi_g(fg, x0):
                        print(f"  Syarat konvergen terpenuhi di x0: |g'({x0})| = {abs(fg.dg(x0)):.6f} < 1")
                    else:
                        print(
                            f"  PERINGATAN: |g'({x0})| >= 1 atau tidak terdefinisi di x0. "
                            "Iterasi mungkin divergen."
                        )
                    return fg
                except (ParserError, ArithmeticError) as err:
                    print(f"  Input g(x) tidak valid: {err}")

        elif pilihan == "2":
            kandidat = usulkan_g(p, x0)
            print(f"\nKandidat g(x) di sekitar x0 = {x0}:")
            for idx, fg in enumerate(kandidat, start=1):
                try:
                    nilai_dg = abs(fg.dg(x0))
                    status = "KONVERGEN" if nilai_dg < 1 else "MUNGKIN DIVERGEN"
                    info_dg = f"{nilai_dg:.6f}"
                except ArithmeticError:
                    status = "TIDAK TERDEFINISI"
                    info_dg = "NaN"
                print(f"  [{idx}] {fg.expr}   |   |g'(x0)| = {info_dg} ({status})")

            while True:
                nomor = int(baca_angka(f"Pilih nomor kandidat (1-{len(kandidat)}, default 1): ", default=1))
                if 1 <= nomor <= len(kandidat):
                    return kandidat[nomor - 1]
                print(f"  Pilih angka antara 1 sampai {len(kandidat)}.")
        else:
            print("  Pilihan tidak valid. Ketik 1 atau 2.")


def menu_iterasi_titik_tetap() -> None:
    print("\n=== METODE ITERASI TITIK TETAP ===")
    print("Gunakan x sebagai variabel. Contoh: e^x - 5x = 0 atau x^3 - 2x - 5")

    while True:
        try:
            p = parse_persamaan(input("\nf(x) = "))
            print(f"  {p}")
            break
        except ParserError as err:
            print(f"  Persamaan tidak valid: {err}")

    x0 = baca_angka("Tebakan awal x0             : ")
    fg = pilih_fungsi_g(p, x0)
    tol = baca_angka("Toleransi (default 1e-6)    : ", default=1e-6)
    maks = int(baca_angka("Maks iterasi (default 100)  : ", default=100))

    akar, tabel, konvergen, pesan = iterasi_titik_tetap(
        f=p.f,
        g=fg.g,
        dg=fg.dg,
        x0=x0,
        toleransi=tol,
        maks_iterasi=maks,
    )

    print(f"\nFungsi iterasi yang dipakai: x = {fg.expr}")
    if tabel:
        print()
        cetak_tabel(tabel)
        print()
    print(pesan)
    if akar is not None:
        print(f"Hampiran akar : x = {akar:.8f}")
        print(f"Nilai f(x)    : {p.f(akar):.3e}")


if __name__ == "__main__":
    while True:
        menu_iterasi_titik_tetap()
        if input("\nCari akar lagi? (y/n): ").strip().lower() != "y":
            break