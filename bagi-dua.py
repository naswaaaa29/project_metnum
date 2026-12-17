import math

def buat_fungsi(teks):
    teks = teks.strip().replace("^", "**")

    ruang = {k: v for k, v in vars(math).items() if not k.startswith("_")}
    ruang["abs"] = abs
    ruang["ln"] = math.log

    kode = compile(teks, "<persamaan>", "eval")

    def f(x):
        return eval(kode, {"__builtins__": {}}, {**ruang, "x": x})

    f(1.0)
    return f


def bagi_dua(f, a, b, toleransi=1e-6, maks_iterasi=100):
    """

    rumus:  c = (a + b) / 2

    Selang [a, b] harus mengurung akar, artinya f(a) dan f(b)
    berlawanan tanda. Setiap iterasi selang dibagi dua, lalu
    diambil separuh yang masih mengurung akar.

    """
    fa, fb = f(a), f(b)

    if fa == 0:
        return a, [], True, "f(a) = 0, jadi a adalah akar."
    if fb == 0:
        return b, [], True, "f(b) = 0, jadi b adalah akar."
    if fa * fb > 0:
        return None, [], False, (
            "f(a) dan f(b) bertanda sama, akar belum terkurung di [a, b]. "
            "Pilih selang lain."
        )

    tabel = []

    for i in range(1, maks_iterasi + 1):
        c = (a + b) / 2
        fc = f(c)
        galat = (b - a) / 2
        tabel.append((i, a, b, c, fa, fb, fc, galat))

        if abs(fc) < toleransi or galat < toleransi:
            return c, tabel, True, f"Konvergen setelah {i} iterasi."

        if fa * fc < 0:
            b, fb = c, fc
        else:
            a, fa = c, fc

    return c, tabel, False, (
        f"Belum mencapai toleransi setelah {maks_iterasi} iterasi."
    )


def cetak_tabel(tabel):
    kepala = ("Iter", "a", "b", "c", "f(a)", "f(b)", "f(c)", "Galat")
    print(f"{kepala[0]:>4} " + " ".join(f"{k:>14}" for k in kepala[1:]))
    print("-" * 124)
    for baris in tabel:
        print(f"{baris[0]:>4} " + " ".join(f"{v:>14.8f}" for v in baris[1:]))


def baca_angka(pesan, default=None):
    while True:
        s = input(pesan).strip()
        if not s and default is not None:
            return default
        try:
            return float(s)
        except ValueError:
            print("  Input harus berupa angka.")


def menu_bagi_dua():
    print("\n=== METODE BAGI DUA (BISECTION) ===")
    print("Gunakan x sebagai variabel")

    while True:
        try:
            f = buat_fungsi(input("f(x) = "))
            break
        except Exception as e:
            print(f"  Persamaan tidak valid ({e}). Coba lagi.")

    a = baca_angka("Batas bawah a        : ")
    b = baca_angka("Batas atas  b        : ")
    tol = baca_angka("Toleransi (default 1e-6): ", default=1e-6)
    maks = int(baca_angka("Maks iterasi (default 100): ", default=100))

    if a > b:
        a, b = b, a

    akar, tabel, konvergen, pesan = bagi_dua(f, a, b, tol, maks)

    print()
    if tabel:
        cetak_tabel(tabel)
        print()
    print(pesan)
    if akar is not None:
        print(f"Hampiran akar : x = {akar:.8f}")
        print(f"Nilai f(x)    : {f(akar):.3e}")


if __name__ == "__main__":
    while True:
        menu_bagi_dua()
        if input("\nCari akar lagi? (y/n): ").strip().lower() != "y":
            break
