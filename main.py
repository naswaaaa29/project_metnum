import importlib.util
import math
import os
import sys
import time
from typing import Callable, List, Optional, Tuple

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Memuat modul lain
def _muat_modul(nama_file: str):
    path = os.path.join(BASE_DIR, nama_file)
    if not os.path.exists(path):
        print(f"[FATAL] File '{nama_file}' tidak ditemukan di {BASE_DIR}.")
        sys.exit(1)
    spec = importlib.util.spec_from_file_location(
        nama_file.replace("-", "_").replace(".py", ""), path
    )
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


try:
    import input as parser_input  # input.py (parser persamaan berbasis sympy)
except ImportError as err:
    print(f"[FATAL] Gagal memuat input.py / sympy: {err}")
    print("Pasang sympy dahulu dengan:  pip install sympy")
    sys.exit(1)

ParserError = parser_input.ParserError
parse_persamaan = parser_input.parse_persamaan
usulkan_g = parser_input.usulkan_g

m_bagi_dua = _muat_modul("bagi-dua.py")
m_posisi_palsu = _muat_modul("posisi-palsu.py")
m_titik_tetap = _muat_modul("iterasi-titik-tetap.py")
m_lokalisasi = _muat_modul("lokalisasi-akar.py")

GARIS = "=" * 78
GARIS_TIPIS = "-" * 78

NAMA_METODE = {
    1: "Bagi Dua",
    2: "Posisi Palsu",
    3: "Iterasi Titik Tetap",
    4: "Newton-Raphson",
    5: "Talibusur (Secant)",
}


# Input & validasi
class BatalInput(Exception): #Dilempar jika pengguna mengetik 'batal' pada prompt angka.
    pass

def _tanya(pesan: str) -> str:
    try:
        return input(pesan).strip()
    except EOFError:
        print("\nInput berakhir. Program ditutup.")
        sys.exit(0)

def baca_angka(
    pesan: str,
    default: Optional[float] = None,
    harus_positif: bool = False,
) -> float: # Baca bilangan real dengan validasi. Koma desimal diterima (1,5 -> 1.5).
    while True:
        s = _tanya(pesan)
        if s.lower() == "batal":
            raise BatalInput()
        if not s and default is not None:
            return default
        try:
            nilai = float(s.replace(",", "."))
        except ValueError:
            print("  [!] Input harus berupa angka (contoh: 2, -1.5, 1e-6).")
            continue
        if not math.isfinite(nilai):
            print("  [!] Angka tidak boleh tak hingga / NaN.")
            continue
        if harus_positif and nilai <= 0:
            print("  [!] Nilai harus lebih besar dari 0.")
            continue
        return nilai

def baca_bulat_positif(pesan: str, default: Optional[int] = None, maksimum: int = 100000) -> int:
    while True:
        s = _tanya(pesan)
        if s.lower() == "batal":
            raise BatalInput()
        if not s and default is not None:
            return default
        try:
            nilai = int(s)
        except ValueError:
            print("  [!] Input harus berupa bilangan bulat (contoh: 100).")
            continue
        if nilai <= 0:
            print("  [!] Nilai harus lebih besar dari 0.")
            continue
        if nilai > maksimum:
            print(f"  [!] Terlalu besar, maksimum {maksimum}.")
            continue
        return nilai

def baca_persamaan():
    print("\nMasukkan persamaan non linear f(x) = 0.")
    print("Contoh : x^3 - 2x - 5   |   e^x - 5x   |   cos(x) = x   |   x^2 - 4 = 0")
    print("Fungsi : sin cos tan asin acos atan sinh cosh tanh exp ln log sqrt abs | konstanta: pi, e")
    while True:
        teks = _tanya("\nf(x) = ")
        try:
            p = parse_persamaan(teks)
            print(f"  -> {p}")
            return p
        except ParserError as err:
            print(f"  [!] Persamaan tidak valid: {err}")

def baca_parameter_umum() -> Tuple[float, int]:
    tol = baca_angka("Toleransi (Enter = 1e-6)      : ", default=1e-6, harus_positif=True)
    maks = baca_bulat_positif("Maks iterasi (Enter = 100)   : ", default=100)
    return tol, maks


# Evaluasi aman & validasi selang
def f_aman(f: Callable[[float], float], x: float) -> Tuple[Optional[float], Optional[str]]:
    try:
        return f(x), None
    except ArithmeticError as err:
        return None, str(err)

def validasi_selang(f, a: float, b: float) -> Tuple[bool, str]: # Validasi selang [a, b] untuk metode tertutup (bagi dua & posisi palsu).
    if a == b:
        return False, "Batas a dan b tidak boleh sama."
    fa, err_a = f_aman(f, a)
    if err_a:
        return False, f"f(a) tidak terdefinisi: {err_a}"
    fb, err_b = f_aman(f, b)
    if err_b:
        return False, f"f(b) tidak terdefinisi: {err_b}"
    if fa * fb > 0:
        return False, (
            f"f(a) = {fa:.4g} dan f(b) = {fb:.4g} bertanda sama -> akar belum terkurung di "
            f"[{a:g}, {b:g}]. Pilih selang lain atau gunakan menu Lokalisasi Akar."
        )
    return True, ""

def baca_selang(f) -> Tuple[float, float]:
    while True:
        a = baca_angka("Batas bawah a               : ")
        b = baca_angka("Batas atas  b               : ")
        if a > b:
            a, b = b, a
            print(f"  (a dan b ditukar otomatis menjadi a = {a:g}, b = {b:g})")
        ok, pesan = validasi_selang(f, a, b)
        if ok:
            return a, b
        print(f"  [!] {pesan}")
        print("      Coba lagi (atau ketik 'batal' untuk kembali ke menu).")


# Newton-Raphson & Secant (inti perhitungan mengembalikan tabel, bukan print)
def newton_raphson(p, x0: float, tol: float, maks: int):
    """Mengembalikan (akar, tabel, konvergen, pesan).
    Baris tabel: (i, x_n, f(x_n), f'(x_n), x_{n+1}, galat)"""
    tabel = []
    xn = x0
    for i in range(1, maks + 1):
        try:
            fx = p.f(xn)
            dfx = p.df(xn)
        except ArithmeticError as err:
            return None, tabel, False, (
                f"Berhenti di iterasi {i}: {err}\nCoba tebakan awal x0 yang lain."
            )
        if abs(dfx) < 1e-14:
            return None, tabel, False, (
                f"Berhenti di iterasi {i}: f'({xn:.6g}) = 0 (garis singgung mendatar).\n"
                "Newton-Raphson tidak dapat dilanjutkan, ganti tebakan awal x0."
            )
        x_baru = xn - fx / dfx
        galat = abs(x_baru - xn)
        tabel.append((i, xn, fx, dfx, x_baru, galat))

        if abs(x_baru) > 1e12:
            return None, tabel, False, f"Iterasi divergen (nilai membesar) pada iterasi ke-{i}."

        try:
            f_baru = p.f(x_baru)
        except ArithmeticError:
            f_baru = None

        if galat < tol or (f_baru is not None and abs(f_baru) < tol):
            return x_baru, tabel, True, f"Konvergen setelah {i} iterasi."
        xn = x_baru
    return xn, tabel, False, f"Belum mencapai toleransi {tol:g} setelah {maks} iterasi."


def secant(f, x0: float, x1: float, tol: float, maks: int): # Mengembalikan (akar, tabel, konvergen, pesan).  Baris tabel: (i, x_{i-1}, x_i, f(x_{i-1}), f(x_i), x_{i+1}, galat)
    tabel = []
    try:
        f0, f1 = f(x0), f(x1)
    except ArithmeticError as err:
        return None, tabel, False, f"Nilai awal tidak valid: {err}"

    for i in range(1, maks + 1):
        penyebut = f1 - f0
        if abs(penyebut) < 1e-300:
            return None, tabel, False, (
                f"Berhenti di iterasi {i}: f(x_i) - f(x_(i-1)) = 0 (pembagian dengan nol).\n"
                "Coba pasangan tebakan awal x0, x1 yang lain."
            )
        x2 = x1 - f1 * (x1 - x0) / penyebut
        if not math.isfinite(x2) or abs(x2) > 1e12:
            return None, tabel, False, f"Iterasi divergen pada iterasi ke-{i}."
        galat = abs(x2 - x1)
        tabel.append((i, x0, x1, f0, f1, x2, galat))
        try:
            f2 = f(x2)
        except ArithmeticError as err:
            return None, tabel, False, f"Berhenti di iterasi {i}: {err}"
        if galat < tol or abs(f2) < tol:
            return x2, tabel, True, f"Konvergen setelah {i} iterasi."
        x0, f0, x1, f1 = x1, f1, x2, f2
    return x1, tabel, False, f"Belum mencapai toleransi {tol:g} setelah {maks} iterasi."

def cetak_tabel_newton(tabel):
    kepala = ("Iter", "x_n", "f(x_n)", "f'(x_n)", "x_{n+1}", "Galat |dx|")
    lebar = (4, 16, 16, 16, 16, 14)
    h = " ".join(f"{k:>{w}}" for k, w in zip(kepala, lebar))
    print(h)
    print("-" * len(h))
    for i, xn, fx, dfx, xb, g in tabel:
        print(f"{i:>4} {xn:>16.8f} {fx:>16.6e} {dfx:>16.6e} {xb:>16.8f} {g:>14.3e}")

def cetak_tabel_secant(tabel):
    kepala = ("Iter", "x_(i-1)", "x_i", "f(x_(i-1))", "f(x_i)", "x_(i+1)", "Galat |dx|")
    lebar = (4, 14, 14, 14, 14, 14, 13)
    h = " ".join(f"{k:>{w}}" for k, w in zip(kepala, lebar))
    print(h)
    print("-" * len(h))
    for i, a, b, fa, fb, c, g in tabel:
        print(f"{i:>4} {a:>14.8f} {b:>14.8f} {fa:>14.4e} {fb:>14.4e} {c:>14.8f} {g:>13.3e}")


# Pembungkus: jalankan satu metode -> hasil seragam (dict)
def _hasil(nomor, akar, tabel, ok, pesan, p, galat_idx, waktu):
    galat = tabel[-1][galat_idx] if tabel else None
    fakar = None
    if akar is not None:
        fakar, _ = f_aman(p.f, akar)
        if ok and abs(akar) > 1e6:
            ok = False
            pesan += (
                "\nPERINGATAN: nilai x sangat besar -> iterasi menuju tak hingga "
                "(f(x) mendekati 0 hanya secara asimtot), bukan akar sebenarnya."
            )
        elif ok and (fakar is None or abs(fakar) > 1.0):
            ok = False
            pesan += (
                "\nPERINGATAN: |f(akar)| masih besar -> titik ini bukan akar sebenarnya "
                "(kemungkinan titik diskontinu / asimtot, mis. 1/x atau tan(x))."
            )
    return {
        "nomor": nomor,
        "metode": NAMA_METODE[nomor],
        "akar": akar,
        "fakar": fakar,
        "iterasi": len(tabel),
        "galat": galat,
        "ok": ok,
        "pesan": pesan,
        "tabel": tabel,
        "waktu": waktu,
    }


def _aman(nomor, fungsi_jalan, p, galat_idx): #Jalankan metode; bila terjadi galat numerik di tengah jalan, kembalikan hasil 'gagal' yang rapi.
    t = time.perf_counter()
    try:
        akar, tabel, ok, pesan = fungsi_jalan()
    except (ArithmeticError, ValueError, OverflowError) as err:
        return _hasil(
            nomor, None, [], False,
            f"Perhitungan berhenti karena galat numerik: {err}\n"
            "Fungsi tidak terdefinisi di salah satu titik iterasi (mis. pembagian dengan nol / akar negatif).",
            p, galat_idx, time.perf_counter() - t,
        )
    return _hasil(nomor, akar, tabel, ok, pesan, p, galat_idx, time.perf_counter() - t)

def jalankan_bagi_dua(p, a, b, tol, maks):
    return _aman(1, lambda: m_bagi_dua.bagi_dua(p.f, a, b, tol, maks), p, 7)

def jalankan_posisi_palsu(p, a, b, tol, maks):
    return _aman(2, lambda: m_posisi_palsu.posisi_palsu(p.f, a, b, tol, maks), p, 7)

def jalankan_titik_tetap(p, fg, x0, tol, maks):
    return _aman(
        3,
        lambda: m_titik_tetap.iterasi_titik_tetap(
            f=p.f, g=fg.g, dg=fg.dg, x0=x0, toleransi=tol, maks_iterasi=maks
        ),
        p, 5,
    )

def jalankan_newton(p, x0, tol, maks):
    return _aman(4, lambda: newton_raphson(p, x0, tol, maks), p, 5)

def jalankan_secant(p, x0, x1, tol, maks):
    return _aman(5, lambda: secant(p.f, x0, x1, tol, maks), p, 6)

def cetak_tabel_metode(nomor: int, tabel):
    if not tabel:
        return
    if nomor == 1:
        m_bagi_dua.cetak_tabel(tabel)
    elif nomor == 2:
        m_posisi_palsu.cetak_tabel(tabel)
    elif nomor == 3:
        m_titik_tetap.cetak_tabel(tabel)
    elif nomor == 4:
        cetak_tabel_newton(tabel)
    elif nomor == 5:
        cetak_tabel_secant(tabel)

def cetak_hasil(p, h: dict, info: str = ""):
    print("\n" + GARIS)
    print(f"  HASIL METODE {h['metode'].upper()}")
    print(GARIS)
    print(f"  Persamaan        : f(x) = {p.expr}")
    if info:
        print(f"  {info}")
    print(f"  Status           : {'BERHASIL' if h['ok'] else 'GAGAL / BELUM KONVERGEN'}")
    print(f"  Keterangan       : {h['pesan']}")
    if h["akar"] is not None:
        print(f"  Hampiran akar    : x = {h['akar']:.10f}")
        if h["fakar"] is not None:
            print(f"  Nilai f(akar)    : {h['fakar']:.3e}")
        print(f"  Jumlah iterasi   : {h['iterasi']}")
        if h["galat"] is not None:
            print(f"  Galat akhir      : {h['galat']:.3e}")
    print(GARIS)


# Lokalisasi akar (tabulasi) & pemilihan selang
def lokalisasi(p, tampilkan_tabel: bool = True):
    """Jalankan lokalisasi akar. Mengembalikan list SelangAkar (bisa kosong)."""
    print("\n--- Lokalisasi Akar (Tabulasi) ---")
    while True:
        x_min = baca_angka("Batas bawah x_min (Enter = -10) : ", default=-10.0)
        x_max = baca_angka("Batas atas  x_max (Enter = 10)  : ", default=10.0)
        if x_min < x_max:
            break
        print("  [!] x_min harus lebih kecil dari x_max.")
    while True:
        step = baca_angka("Lebar langkah (Enter = 0.5)       : ", default=0.5, harus_positif=True)
        if (x_max - x_min) / step <= 200000:
            break
        print("  [!] Jumlah titik terlalu banyak (maks 200.000). Perbesar lebar langkah.")

    daftar, tabel, ada, pesan = m_lokalisasi.lokalisasi_akar(p, x_min, x_max, step)
    if tampilkan_tabel and tabel:
        if len(tabel) <= 80:
            print()
            m_lokalisasi.cetak_tabel(tabel)
        else:
            print(f"\n(Tabel {len(tabel)} baris terlalu panjang; hanya baris perubahan tanda ditampilkan.)")
            for no, xv, fv, ket in tabel:
                if fv is not None and ket != "-":
                    print(f"  x = {xv:>10.6f}   f(x) = {fv:>14.6e}   {ket}")
    print("\n" + pesan)
    if ada:
        m_lokalisasi.cetak_daftar_selang(daftar)
    return daftar

def menu_lokalisasi(p):
    print("\n=== LOKALISASI AKAR (METODE TABULASI) ===")
    print("(ketik 'batal' untuk kembali)")
    lokalisasi(p)

def pilih_selang_atau_manual(p) -> Tuple[float, float]: # Pilih selang hasil lokalisasi otomatis atau ketik manual. Mengembalikan (a, b).
    print("\nCara menentukan selang:")
    print("  1. Ketik manual")
    print("  2. Cari otomatis dengan lokalisasi akar")
    while True:
        pil = _tanya("Pilih (1/2, Enter = 1): ") or "1"
        if pil in ("1", "2"):
            break
        print("  [!] Pilih 1 atau 2.")
    if pil == "1":
        return baca_selang(p.f)

    daftar = lokalisasi(p, tampilkan_tabel=False)
    daftar = [s for s in daftar if not s.tepat]
    if not daftar:
        print("  Tidak ada selang yang bisa dipakai. Masukkan selang secara manual.")
        return baca_selang(p.f)
    nomor = baca_bulat_positif(
        f"Pilih nomor selang (1-{len(daftar)}): ", maksimum=len(daftar)
    )
    s = daftar[nomor - 1]
    return s.a, s.b


# Menu tiap metode
def menu_bagi_dua(p):
    print("\n=== METODE BAGI DUA (BISECTION) ===")
    print("Rumus: c = (a + b) / 2   (ketik 'batal' untuk kembali)")
    a, b = pilih_selang_atau_manual(p)
    tol, maks = baca_parameter_umum()
    h = jalankan_bagi_dua(p, a, b, tol, maks)
    print()
    cetak_tabel_metode(1, h["tabel"])
    cetak_hasil(p, h, f"Selang awal       : [{a:g}, {b:g}]")

def menu_posisi_palsu(p):
    print("\n=== METODE POSISI PALSU (REGULA FALSI) ===")
    print("Rumus: c = b - f(b)(b - a) / (f(b) - f(a))   (ketik 'batal' untuk kembali)")
    a, b = pilih_selang_atau_manual(p)
    tol, maks = baca_parameter_umum()
    h = jalankan_posisi_palsu(p, a, b, tol, maks)
    print()
    cetak_tabel_metode(2, h["tabel"])
    cetak_hasil(p, h, f"Selang awal       : [{a:g}, {b:g}]")

def baca_x0_valid(p, pesan: str) -> float:
    while True:
        x0 = baca_angka(pesan)
        _, err = f_aman(p.f, x0)
        if err is None:
            return x0
        print(f"  [!] f(x0) tidak terdefinisi: {err}")

def menu_titik_tetap(p):
    print("\n=== METODE ITERASI TITIK TETAP ===")
    print("Rumus: x_(n+1) = g(x_n)   (ketik 'batal' untuk kembali)")
    x0 = baca_x0_valid(p, "Tebakan awal x0              : ")
    fg = m_titik_tetap.pilih_fungsi_g(p, x0)
    tol, maks = baca_parameter_umum()
    h = jalankan_titik_tetap(p, fg, x0, tol, maks)
    print(f"\nFungsi iterasi yang dipakai: x = {fg.expr}\n")
    cetak_tabel_metode(3, h["tabel"])
    cetak_hasil(p, h, f"Tebakan awal x0   : {x0:g}   |  g(x) = {fg.expr}")

def menu_newton(p):
    print("\n=== METODE NEWTON-RAPHSON ===")
    print("Rumus: x_(n+1) = x_n - f(x_n)/f'(x_n)   (ketik 'batal' untuk kembali)")
    print(f"  f'(x) = {p.turunan}")
    x0 = baca_x0_valid(p, "Tebakan awal x0              : ")
    tol, maks = baca_parameter_umum()
    h = jalankan_newton(p, x0, tol, maks)
    print()
    cetak_tabel_metode(4, h["tabel"])
    cetak_hasil(p, h, f"Tebakan awal x0   : {x0:g}")

def menu_secant(p):
    print("\n=== METODE TALIBUSUR / SECANT ===")
    print("Rumus: x_(i+1) = x_i - f(x_i)(x_i - x_(i-1)) / (f(x_i) - f(x_(i-1)))")
    print("(ketik 'batal' untuk kembali)")
    while True:
        x0 = baca_x0_valid(p, "Tebakan awal x0              : ")
        x1 = baca_x0_valid(p, "Tebakan awal x1              : ")
        if x0 == x1:
            print("  [!] x0 dan x1 harus berbeda.")
            continue
        break
    tol, maks = baca_parameter_umum()
    h = jalankan_secant(p, x0, x1, tol, maks)
    print()
    cetak_tabel_metode(5, h["tabel"])
    cetak_hasil(p, h, f"Tebakan awal     : x0 = {x0:g}, x1 = {x1:g}")


# Perbandingan 5 metode
def akar_referensi(p, a: float, b: float) -> Optional[float]: # Akar pembanding berpresisi tinggi (bagi dua 200 langkah pada selang pengurung akar).
    try:
        fa, fb = p.f(a), p.f(b)
        if fa == 0:
            return a
        if fb == 0:
            return b
        if fa * fb > 0:
            return None
        for _ in range(200):
            c = (a + b) / 2
            fc = p.f(c)
            if fc == 0:
                return c
            if fa * fc < 0:
                b, fb = c, fc
            else:
                a, fa = c, fc
        return (a + b) / 2
    except ArithmeticError:
        return None

def menu_perbandingan(p):
    print("\n=== PERBANDINGAN 5 METODE ===")
    print("Satu persamaan, satu selang, lima metode dijalankan sekaligus.")
    print("(ketik 'batal' pada isian angka untuk kembali)")
    a, b = pilih_selang_atau_manual(p)
    tol, maks = baca_parameter_umum()

    x0_tengah = (a + b) / 2.0
    _, err_tengah = f_aman(p.f, x0_tengah)
    if err_tengah:
        # fallback: geser sedikit dari titik tengah
        x0_tengah = a + 0.4 * (b - a)
    print("\nTebakan awal yang dipakai:")
    print(f"  Newton-Raphson & Titik Tetap : x0 = {x0_tengah:g} (titik tengah selang)")
    print(f"  Secant                       : x0 = {a:g}, x1 = {b:g} (ujung selang)")

    print("\nFungsi iterasi g(x) untuk Titik Tetap:")
    print("  1. Otomatis (kandidat dengan |g'(x0)| terkecil)")
    print("  2. Pilih / ketik sendiri")
    pil = _tanya("Pilih (1/2, Enter = 1): ") or "1"
    if pil == "2":
        fg = m_titik_tetap.pilih_fungsi_g(p, x0_tengah)
    else:
        fg = usulkan_g(p, x0_tengah)[0]
    try:
        dg0 = abs(fg.dg(x0_tengah))
    except ArithmeticError:
        dg0 = float("inf")
    print(f"  g(x) = {fg.expr}   |   |g'(x0)| = {dg0:.6f}", end="")
    print("  (syarat konvergen terpenuhi)" if dg0 < 1 else "  (PERINGATAN: |g'(x0)| >= 1, mungkin divergen)")

    hasil: List[dict] = [
        jalankan_bagi_dua(p, a, b, tol, maks),
        jalankan_posisi_palsu(p, a, b, tol, maks),
        jalankan_titik_tetap(p, fg, x0_tengah, tol, maks),
        jalankan_newton(p, x0_tengah, tol, maks),
        jalankan_secant(p, a, b, tol, maks),
    ]

    for h in hasil:
        print("\n" + GARIS_TIPIS)
        print(f"  [{h['nomor']}] {h['metode']}")
        print(GARIS_TIPIS)
        if h["tabel"]:
            cetak_tabel_metode(h["nomor"], h["tabel"])
            print()
        print(f"  {h['pesan']}")

    ref = akar_referensi(p, a, b)
    if ref is not None:
        f_ref, _ = f_aman(p.f, ref)
        if f_ref is None or abs(f_ref) > 1e-6:
            ref = None  # bukan akar sebenarnya (mis. asimtot), jangan dipakai sebagai pembanding

    print("\n" + GARIS)
    print("  RINGKASAN PERBANDINGAN HASIL 5 METODE")
    print(GARIS)
    print(f"  f(x) = {p.expr}")
    print(f"  Selang [{a:g}, {b:g}]  |  Toleransi = {tol:g}  |  Maks iterasi = {maks}")
    print(GARIS_TIPIS)
    print(f"{'Metode':<20}{'Akar':>16}{'|f(akar)|':>12}{'Iter':>6}{'Galat akhir':>13}{'Status':>10}")
    print(GARIS_TIPIS)
    for h in hasil:
        akar_s = f"{h['akar']:.10f}" if h["akar"] is not None else "-"
        fa_s = f"{abs(h['fakar']):.2e}" if h["fakar"] is not None else "-"
        gal_s = f"{h['galat']:.2e}" if h["galat"] is not None else "-"
        st = "Sukses" if h["ok"] else "Gagal"
        print(f"{h['metode']:<20}{akar_s:>16}{fa_s:>12}{h['iterasi']:>6}{gal_s:>13}{st:>10}")
    print(GARIS_TIPIS)

    if ref is not None:
        print(f"\n  Akar pembanding (bagi dua presisi tinggi) : {ref:.12f}")
        print(f"  {'Metode':<20}{'|akar - pembanding|':>22}")
        for h in hasil:
            if h["akar"] is not None:
                print(f"  {h['metode']:<20}{abs(h['akar'] - ref):>22.3e}")
            else:
                print(f"  {h['metode']:<20}{'-':>22}")

    sukses = [h for h in hasil if h["ok"]]
    gagal = [h for h in hasil if not h["ok"]]
    print("\n  KESIMPULAN")
    if not sukses:
        print("  - Tidak ada metode yang berhasil konvergen. Periksa selang / toleransi / persamaan.")
    else:
        tercepat = min(sukses, key=lambda h: h["iterasi"])
        print(f"  - Iterasi paling sedikit   : {tercepat['metode']} ({tercepat['iterasi']} iterasi)")
        kandidat = [h for h in sukses if h["fakar"] is not None]
        if kandidat:
            akurat = min(kandidat, key=lambda h: abs(h["fakar"]))
            print(f"  - |f(akar)| terkecil       : {akurat['metode']} ({abs(akurat['fakar']):.2e})")
        akar_sukses = [h["akar"] for h in sukses]
        selisih = max(akar_sukses) - min(akar_sukses)
        if selisih < max(10 * tol, 1e-9):
            print(f"  - Semua metode yang sukses menuju akar yang sama (selisih maks {selisih:.2e}).")
        else:
            print(
                f"  - Akar yang dihasilkan berbeda (selisih maks {selisih:.2e}); "
                "persamaan mungkin punya lebih dari satu akar di sekitar selang ini."
            )
    for h in gagal:
        baris = h["pesan"].splitlines()
        alasan = next((b for b in baris if b.startswith("PERINGATAN")), baris[0])
        print(f"  - {h['metode']} gagal: {alasan}")
    print(GARIS)

# Menu utama
def tampilkan_menu(p):
    print("\n" + GARIS)
    print("   PENCARIAN AKAR REAL PERSAMAAN NON LINEAR")
    print(GARIS)
    print(f"  Persamaan aktif : f(x) = {p.expr}")
    print(GARIS_TIPIS)
    print("  1. Metode Bagi Dua")
    print("  2. Metode Posisi Palsu")
    print("  3. Metode Iterasi Titik Tetap")
    print("  4. Metode Newton-Raphson")
    print("  5. Metode Talibusur / Secant")
    print("  6. Bandingkan hasil kelima metode")
    print("  7. Lokalisasi akar (cari selang / tebakan awal)")
    print("  8. Ganti persamaan")
    print("  0. Keluar")
    print(GARIS_TIPIS)

def main():
    print(GARIS)
    print("\t\tPROGRAM PENCARIAN AKAR PERSAMAAN NON LINEAR")
    print("\tBagi Dua | Posisi Palsu | Titik Tetap | Newton-Raphson | Secant")
    print(GARIS)
    p = baca_persamaan()

    aksi = {
        "1": menu_bagi_dua,
        "2": menu_posisi_palsu,
        "3": menu_titik_tetap,
        "4": menu_newton,
        "5": menu_secant,
        "6": menu_perbandingan,
        "7": menu_lokalisasi,
    }

    while True:
        tampilkan_menu(p)
        pil = _tanya("Pilih menu (0-8): ")
        if pil == "0":
            print("\nTerima kasih telah menggunakan program. Sampai jumpa!")
            break
        elif pil == "8":
            p = baca_persamaan()
        elif pil in aksi:
            try:
                aksi[pil](p)
            except BatalInput:
                print("\n  (Dibatalkan, kembali ke menu utama.)")
            except KeyboardInterrupt:
                print("\n  (Dihentikan, kembali ke menu utama.)")
            except (ArithmeticError, ValueError, OverflowError) as err:
                print(f"\n  [!] Terjadi galat numerik: {err}")
            _tanya("\nTekan Enter untuk kembali ke menu...")
        else:
            print("  [!] Pilihan tidak valid. Ketik angka 0 sampai 8.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nProgram dihentikan pengguna.")
