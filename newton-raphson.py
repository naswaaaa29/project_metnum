import math

from sympy import (
    Abs,
    E,
    acos,
    asin,
    atan,
    cos,
    cosh,
    diff,
    exp,
    lambdify,
    log,
    pi,
    sin,
    sinh,
    sqrt,
    symbols,
    tan,
    tanh,
)
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

x = symbols("x")


def baca_persamaan(teks):
    """Mengubah teks persamaan dari pengguna menjadi ekspresi SymPy."""
    teks = teks.strip()

    if not teks:
        raise ValueError("Persamaan tidak boleh kosong.")

    # Mendukung bentuk f(x) = ... dan bentuk ... = ...
    if "=" in teks:
        kiri, kanan = teks.split("=", 1)
        kiri = kiri.strip()
        kanan = kanan.strip()

        if kiri.lower() in ("f(x)", "y"):
            teks = kanan
        else:
            teks = f"({kiri}) - ({kanan})"

    transformations = standard_transformations + (
        implicit_multiplication_application,
        convert_xor,
    )

    local_dict = {
        "x": x,
        "e": E,
        "E": E,
        "pi": pi,
        "sin": sin,
        "cos": cos,
        "tan": tan,
        "asin": asin,
        "acos": acos,
        "atan": atan,
        "sinh": sinh,
        "cosh": cosh,
        "tanh": tanh,
        "exp": exp,
        "log": log,
        "ln": log,
        "sqrt": sqrt,
        "abs": Abs,
    }

    ekspresi = parse_expr(
        teks,
        local_dict=local_dict,
        transformations=transformations,
        evaluate=True,
    )

    variabel_lain = ekspresi.free_symbols - {x}
    if variabel_lain:
        nama = ", ".join(sorted(str(v) for v in variabel_lain))
        raise ValueError(f"Variabel yang boleh dipakai hanya x. Ditemukan: {nama}")

    return ekspresi


def input_float(pesan, nilai_default=None):
    """Meminta input bilangan desimal, mendukung koma sebagai pemisah desimal."""
    while True:
        teks = input(pesan).strip()

        if not teks and nilai_default is not None:
            return nilai_default

        try:
            return float(teks.replace(",", "."))
        except ValueError:
            print("Input harus berupa angka. Coba lagi.")


def input_int(pesan, nilai_default=None):
    """Meminta input bilangan bulat positif."""
    while True:
        teks = input(pesan).strip()

        if not teks and nilai_default is not None:
            return nilai_default

        try:
            nilai = int(teks)
        except ValueError:
            print("Input harus berupa bilangan bulat. Coba lagi.")
            continue

        if nilai <= 0:
            print("Input harus lebih besar dari 0. Coba lagi.")
            continue

        return nilai


def hitung_nilai(fungsi, nilai_x):
    """Menghitung nilai fungsi dan memastikan hasilnya bilangan real berhingga."""
    hasil = float(fungsi(nilai_x))

    if not math.isfinite(hasil):
        raise ValueError("Hasil perhitungan tidak berhingga.")

    return hasil


def newton_raphson(f_ekspresi, x0, toleransi, maks_iterasi):
    """Mencari akar dengan metode Newton-Raphson dan menampilkan tabel iterasi."""
    f_turunan_ekspresi = diff(f_ekspresi, x)

    f = lambdify(x, f_ekspresi, "math")
    f_turunan = lambdify(x, f_turunan_ekspresi, "math")

    print(f"\nf(x)  = {f_ekspresi}")
    print(f"f'(x) = {f_turunan_ekspresi}")
    print("\nRumus Newton-Raphson:")
    print("x(n+1) = x(n) - f(x(n)) / f'(x(n))")

    judul_turunan = "f'(x(n))"

    print("\n" + "-" * 104)
    print(
        f"{'Iterasi':^8} {'x(n)':^16} {'f(x(n))':^18} "
        f"{judul_turunan:^18} {'x(n+1)':^16} {'Galat':^16}"
    )
    print("-" * 104)

    xn = x0

    for iterasi in range(1, maks_iterasi + 1):
        try:
            f_xn = hitung_nilai(f, xn)
            f_turunan_xn = hitung_nilai(f_turunan, xn)
        except (ValueError, ZeroDivisionError, OverflowError) as error:
            print(f"\nPerhitungan berhenti pada x = {xn}: {error}")
            print("Coba gunakan tebakan awal x0 yang lain.")
            return None

        if abs(f_turunan_xn) < 1e-14:
            print(f"\nPerhitungan berhenti karena f'({xn}) = 0.")
            print("Metode Newton-Raphson tidak dapat dilanjutkan. Ganti nilai x0.")
            return None

        xn_baru = xn - (f_xn / f_turunan_xn)
        galat = abs(xn_baru - xn)

        print(
            f"{iterasi:^8} {xn:16.10f} {f_xn:18.10f} "
            f"{f_turunan_xn:18.10f} {xn_baru:16.10f} {galat:16.6e}"
        )

        try:
            f_xn_baru = hitung_nilai(f, xn_baru)
        except (ValueError, ZeroDivisionError, OverflowError):
            f_xn_baru = None

        if galat < toleransi:
            print("-" * 104)
            print(f"\nAkar yang ditemukan      : {xn_baru:.10f}")
            if f_xn_baru is not None:
                print(f"Nilai f(akar)            : {f_xn_baru:.6e}")
            print(f"Jumlah iterasi           : {iterasi}")
            return xn_baru

        xn = xn_baru

    print("-" * 104)
    print(f"\nBelum konvergen setelah {maks_iterasi} iterasi.")
    print("Coba tambah maksimum iterasi atau gunakan tebakan awal x0 yang lain.")
    return None


def main():
    print("=" * 60)
    print("PENCARIAN AKAR DENGAN METODE NEWTON-RAPHSON")
    print("=" * 60)
    print("Contoh persamaan: x^3 - x - 1")
    print("Contoh lain     : cos(x) - x  atau  e^x - 3x")

    while True:
        teks_persamaan = input("\nMasukkan persamaan f(x): ")

        try:
            f_ekspresi = baca_persamaan(teks_persamaan)
            break
        except Exception as error:
            print(f"Persamaan tidak dapat dibaca: {error}")
            print("Periksa lagi penulisannya, lalu coba lagi.")

    x0 = input_float("Masukkan tebakan awal x0: ")
    toleransi = input_float(
        "Masukkan toleransi [Enter untuk 0.000001]: ",
        nilai_default=1e-6,
    )
    maks_iterasi = input_int(
        "Masukkan maksimum iterasi [Enter untuk 100]: ",
        nilai_default=100,
    )

    if toleransi <= 0:
        print("Toleransi harus lebih besar dari 0.")
        return

    newton_raphson(f_ekspresi, x0, toleransi, maks_iterasi)


if __name__ == "__main__":
    main()