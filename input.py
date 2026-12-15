import math
import re
from dataclasses import dataclass
from typing import Callable, List

import sympy as sp
from sympy.parsing.sympy_parser import (
    parse_expr,
    standard_transformations,
    implicit_multiplication_application,
    convert_xor,
)

x = sp.Symbol("x", real=True)

# Fungsi & konstanta yang diizinkan user. Selain ini akan ditolak.
_FUNGSI_BOLEH = {
    "sin": sp.sin, "cos": sp.cos, "tan": sp.tan,
    "asin": sp.asin, "acos": sp.acos, "atan": sp.atan,
    "sinh": sp.sinh, "cosh": sp.cosh, "tanh": sp.tanh,
    "exp": sp.exp, "log": sp.log, "ln": sp.log,
    "log10": lambda u: sp.log(u, 10),
    "log2": lambda u: sp.log(u, 2),
    "sqrt": sp.sqrt, "abs": sp.Abs, "Abs": sp.Abs,
}
_KONSTANTA_BOLEH = {"pi": sp.pi, "e": sp.E, "E": sp.E}

_LOCAL_DICT = {**_FUNGSI_BOLEH, **_KONSTANTA_BOLEH, "x": x}

# "2x" -> 2*x, "x^2" -> x**2, "3(x+1)" -> 3*(x+1)
_TRANSFORMASI = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)

# Karakter yang boleh muncul di input (daftar putih)
_POLA_AMAN = re.compile(r"^[0-9A-Za-z_+\-*/^().,=\s]+$")
_KATA_TERLARANG = ("__", "import", "eval", "exec", "open", "lambda", "os.", "sys.")


#Buat pesan error ke user
class ParserError(ValueError):
    pass


#Hasil parsing
@dataclass
class PersamaanInput:
    #Hasil parsing persamaan f(x) = 0.
    teks_asli: str
    expr: sp.Expr
    turunan: sp.Expr
    f: Callable[[float], float]
    df: Callable[[float], float]

    def __str__(self):
        return f"f(x) = {self.expr}   |   f'(x) = {self.turunan}"


@dataclass
class FungsiG:
    #Hasil parsing fungsi iterasi g(x) untuk x = g(x).
    teks_asli: str
    expr: sp.Expr
    turunan: sp.Expr
    g: Callable[[float], float]
    dg: Callable[[float], float]

    def __str__(self):
        return f"g(x) = {self.expr}   |   g'(x) = {self.turunan}"


# Fungsi bant
def _bersihkan(teks: str) -> str:
    if not isinstance(teks, str) or not teks.strip():
        raise ParserError("Persamaan tidak boleh kosong.")

    teks = teks.strip()
    # Ubah ekspresi populer: "f(x) =" / "y =" di depan dibuang
    teks = re.sub(r"^\s*(f\s*\(\s*x\s*\)|y)\s*=\s*(?!=)", "", teks, flags=re.IGNORECASE)

    low = teks.lower()
    for kata in _KATA_TERLARANG:
        if kata in low:
            raise ParserError(f"Input mengandung kata yang tidak diizinkan: '{kata}'.")
    if not _POLA_AMAN.match(teks):
        raise ParserError(
            "Input mengandung karakter yang tidak diizinkan. "
            "Gunakan angka, x, + - * / ^ ( ) dan fungsi seperti sin, cos, exp, ln."
        )
    if "," in teks:
        raise ParserError(
            "Gunakan titik (.) untuk desimal, misalnya 1.5 bukan 1,5."
        )
    return teks


def _ke_ekspresi(teks: str) -> sp.Expr:
    teks = _bersihkan(teks)

    if teks.count("=") > 1:
        raise ParserError("Hanya boleh ada satu tanda '='.")

    try:
        if "=" in teks:
            kiri, kanan = teks.split("=")
            if not kiri.strip() or not kanan.strip():
                raise ParserError("Sisi kiri atau kanan tanda '=' kosong.")
            expr = (
                parse_expr(kiri, local_dict=_LOCAL_DICT, transformations=_TRANSFORMASI)
                - parse_expr(kanan, local_dict=_LOCAL_DICT, transformations=_TRANSFORMASI)
            )
        else:
            expr = parse_expr(teks, local_dict=_LOCAL_DICT, transformations=_TRANSFORMASI)
    except ParserError:
        raise
    except Exception as err:
        raise ParserError(
            "Persamaan tidak bisa dibaca. Contoh format yang benar: "
            "'exp(x) - 5*x', 'x^3 - 2x - 5', atau 'cos(x) = x'. "
            f"(Detail: {err})"
        )

    expr = sp.sympify(expr)

    # Variabel harus x saja
    asing = {s for s in expr.free_symbols if s.name != "x"}
    if asing:
        nama = ", ".join(sorted(s.name for s in asing))
        raise ParserError(
            f"Ada simbol/fungsi tidak dikenal: {nama}. "
            "Gunakan hanya variabel x dan fungsi seperti sin, cos, exp, ln, sqrt."
        )

    # Pastikan tidak ada fungsi di luar daftar putih
    for fn in expr.atoms(sp.Function):
        if fn.func.__name__.lower() not in {
            "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh",
            "tanh", "exp", "log", "abs",
        }:
            raise ParserError(f"Fungsi '{fn.func.__name__}' tidak didukung.")

    return expr


def _bungkus_numerik(expr: sp.Expr, nama: str) -> Callable[[float], float]:
    #Ubah ekspresi sympy jadi fungsi float
    mentah = sp.lambdify(x, expr, modules=["math"])

    def fungsi(nilai: float) -> float:
        try:
            hasil = mentah(float(nilai))
        except ZeroDivisionError:
            raise ArithmeticError(f"{nama}({nilai}) tidak terdefinisi (pembagian dengan nol).")
        except OverflowError:
            raise ArithmeticError(f"{nama}({nilai}) terlalu besar (overflow).")
        except (ValueError, TypeError) as err:
            raise ArithmeticError(f"{nama}({nilai}) tidak terdefinisi di bilangan real: {err}")
        if isinstance(hasil, complex):
            if abs(hasil.imag) > 1e-12:
                raise ArithmeticError(f"{nama}({nilai}) bernilai kompleks.")
            hasil = hasil.real
        hasil = float(hasil)
        if math.isnan(hasil) or math.isinf(hasil):
            raise ArithmeticError(f"{nama}({nilai}) bernilai tak hingga atau NaN.")
        return hasil

    return fungsi


# Fungsi publik
def parse_persamaan(teks: str) -> PersamaanInput:
    #Ubah teks persamaan non linear menjadi f(x) dan f'(x).
    expr = _ke_ekspresi(teks)
    if not expr.has(x):
        raise ParserError("Persamaan harus mengandung variabel x.")

    turunan = sp.diff(expr, x)
    return PersamaanInput(
        teks_asli=teks,
        expr=expr,
        turunan=turunan,
        f=_bungkus_numerik(expr, "f"),
        df=_bungkus_numerik(turunan, "f'"),
    )


def parse_g(teks: str) -> FungsiG:
    #Ubah teks fungsi iterasi g(x) (untuk x = g(x)) menjadi g(x) dan g'(x).
    if "=" in teks and not re.match(r"^\s*g\s*\(\s*x\s*\)\s*=", teks, re.IGNORECASE):
        raise ParserError("Tulis g(x) saja tanpa tanda '=', misalnya: exp(x)/5")
    teks = re.sub(r"^\s*g\s*\(\s*x\s*\)\s*=\s*", "", teks, flags=re.IGNORECASE)

    expr = _ke_ekspresi(teks)
    turunan = sp.diff(expr, x)
    return FungsiG(
        teks_asli=teks,
        expr=expr,
        turunan=turunan,
        g=_bungkus_numerik(expr, "g"),
        dg=_bungkus_numerik(turunan, "g'"),
    )


def usulkan_g(p: PersamaanInput, x0: float) -> List[FungsiG]:
    #Menyusun kandidat g(x) otomatis dari f(x) = 0 supaya user tidak harus mengubah bentuk persamaan sendiri. Hasil diurutkan dari |g'(x0)| terkecil (makin kecil makin mungkin konvergen; syaratnya |g'(x)| < 1).

    kandidat_expr = []

    try:
        k = p.df(x0)
        if abs(k) > 1e-12:
            kandidat_expr.append(x - p.expr / sp.Float(k))
    except ArithmeticError:
        pass

    kandidat_expr.append(x - p.expr)
    kandidat_expr.append(x + p.expr)

    hasil = []
    for e in kandidat_expr:
        e = sp.simplify(e)
        d = sp.diff(e, x)
        hasil.append(
            FungsiG(
                teks_asli=str(e),
                expr=e,
                turunan=d,
                g=_bungkus_numerik(e, "g"),
                dg=_bungkus_numerik(d, "g'"),
            )
        )

    def nilai_dg(fg: FungsiG) -> float:
        try:
            return abs(fg.dg(x0))
        except ArithmeticError:
            return float("inf")

    hasil.sort(key=nilai_dg)
    return hasil


def cek_konvergensi_g(fg: FungsiG, x0: float) -> bool:
    #True jika |g'(x0)| < 1 (syarat cukup dari teorema kekonvergenan)
    try:
        return abs(fg.dg(x0)) < 1
    except ArithmeticError:
        return False

#Pengujian
if __name__ == "__main__":
    print("=== Uji parser ===\n")

    p1 = parse_persamaan("e^x - 5x = 0")
    print(p1)
    print("f(0.5) =", p1.f(0.5), "| f'(0.5) =", p1.df(0.5), "\n")

    p2 = parse_persamaan("x^5 - 3x^3 + x^2 - 1")
    print(p2)
    for akar in (-1.8392867552, -0.618033988749895, 1.61803398874989):
        print(f"  f({akar}) = {p2.f(akar):.2e}")

    print("\nKandidat g(x) untuk e^x - 5x = 0, x0 = 0.3:")
    for fg in usulkan_g(p1, 0.3):
        print(f"  {fg}   -> |g'(x0)| = {abs(fg.dg(0.3)):.4f}   konvergen? {cek_konvergensi_g(fg, 0.3)}")

    print("\nUji input salah:")
    for salah in ("", "x + y", "import os", "2,5x", "foo(x)", "sin(x"):
        try:
            parse_persamaan(salah)
        except ParserError as err:
            print(f"  '{salah}' -> {err}")

    print("\n=== Tes Manual ===")
    while True:
        teks = input("\nMasukkan persamaan f(x): ").strip()
        if not teks:
            break
        try:
            hasil = parse_persamaan(teks)
            print(" ", hasil)
            nilai = float(input("  Hitung di x = ") or 0)
            print(f"  f({nilai}) = {hasil.f(nilai)}   f'({nilai}) = {hasil.df(nilai)}")
        except (ParserError, ArithmeticError, ValueError) as err:
            print("  Error:", err)