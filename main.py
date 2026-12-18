import importlib.util
import math
import os
import sys
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

# Konstanta
TOLERANSI = 1e-6                 # default sama dengan file metode lain
TANPA_BATAS = sys.maxsize        # "tidak ada batas iterasi"
BATAS_DIVERGEN = 1e12            # |x| di atas ini dianggap divergen
JENDELA_STAGNAN = 5000           # iterasi berturut-turut tanpa kemajuan => berhenti
LEBAR = 78

TAHAP_LOKALISASI = [
    (-10.0, 10.0, 0.5),      # default pada lokalisasi-akar.py
    (-10.0, 10.0, 0.1),
    (-100.0, 100.0, 0.5),
    (-100.0, 100.0, 0.1),
    (-1000.0, 1000.0, 0.5),
]


# Memuat modul (nama file memakai tanda hubung, jadi tidak bisa 'import' biasa)
def _muat_modul(nama_berkas: str, nama_modul: str):
    jalur = os.path.join(BASE, nama_berkas)
    if not os.path.isfile(jalur):
        raise FileNotFoundError(f"File '{nama_berkas}' tidak ditemukan di folder {BASE}.")
    spec = importlib.util.spec_from_file_location(nama_modul, jalur)
    modul = importlib.util.module_from_spec(spec)
    sys.modules[nama_modul] = modul
    spec.loader.exec_module(modul)
    return modul

try:
    import input as modul_input                         # input.py (parser + g(x))
    mod_lokalisasi = _muat_modul("lokalisasi-akar.py", "lokalisasi_akar_mod")
    mod_bagi_dua = _muat_modul("bagi-dua.py", "bagi_dua_mod")
    mod_posisi_palsu = _muat_modul("posisi-palsu.py", "posisi_palsu_mod")
    mod_titik_tetap = _muat_modul("iterasi-titik-tetap.py", "titik_tetap_mod")
except ModuleNotFoundError as err:
    print(f"[ERROR] Pustaka belum terpasang: {err}. Jalankan: pip install sympy")
    sys.exit(1)
except (FileNotFoundError, SyntaxError) as err:
    print(f"[ERROR] Gagal memuat program pendukung: {err}")
    sys.exit(1)

ParserError = modul_input.ParserError


# Struktur data hasil & penjaga iterasi
@dataclass
class HasilMetode:
    nama: str
    persamaan_aktif: List[str]
    tebakan: str
    baris: List[Tuple] = field(default_factory=list)
    akar: Optional[float] = None
    fakar: Optional[float] = None
    jumlah_iterasi: int = 0
    konvergen: bool = False
    pesan: str = ""
    catatan: List[str] = field(default_factory=list)

class IterasiTerhenti(ArithmeticError):
    pass

class PenjagaIterasi:
    def __init__(self, f):
        self.f = f
        self.dilihat = set()
        self.terbaik = float("inf")
        self.tanpa_kemajuan = 0

    def periksa(self, x: float, fx: Optional[float] = None) -> None:
        if not math.isfinite(x):
            raise IterasiTerhenti("Nilai iterasi menjadi tak hingga/NaN.")
        if abs(x) > BATAS_DIVERGEN:
            raise IterasiTerhenti(
                f"Iterasi divergen (|x| melebihi {BATAS_DIVERGEN:.0e})."
            )
        kunci = round(x, 12)
        if kunci in self.dilihat:
            raise IterasiTerhenti(
                "Iterasi berulang pada nilai yang sama (siklus), tidak akan konvergen."
            )
        self.dilihat.add(kunci)

        if fx is None:
            fx = self.f(x)
        if abs(fx) < self.terbaik:
            self.terbaik = abs(fx)
            self.tanpa_kemajuan = 0
        else:
            self.tanpa_kemajuan += 1
            if self.tanpa_kemajuan >= JENDELA_STAGNAN:
                raise IterasiTerhenti(
                    f"Tidak ada kemajuan setelah {JENDELA_STAGNAN} iterasi berturut-turut "
                    "(|f(x)| tidak mengecil), iterasi dihentikan."
                )


class KeluarProgram(Exception):
    pass

def tanya(pesan: str) -> str:
    try:
        return input(pesan)
    except (EOFError, KeyboardInterrupt):
        print()
        raise KeluarProgram()

def garis(ch: str = "=") -> None:
    print(ch * LEBAR)

def fmt(v: Optional[float], bentuk: str) -> str:
    return "-" if v is None else format(v, bentuk)


# Validasi hasil akhir
def akar_valid(fakar: float, fa: float, fb: float) -> bool:
    """
    Memastikan hampiran benar-benar akar, bukan titik singular (mis. 1/x, tan x)
    yang juga memberi perubahan tanda. Akar valid bila |f(akar)| kecil.
    """
    batas = max(1e-3, 1e-4 * max(abs(fa), abs(fb)))
    return abs(fakar) <= batas


def selesaikan(hasil: HasilMetode, p, s) -> HasilMetode:
    """Isi f(akar), validasi akar, dan beri catatan bila perlu."""
    if hasil.akar is None:
        hasil.konvergen = False
        return hasil

    try:
        hasil.fakar = p.f(hasil.akar)
    except ArithmeticError as err:
        hasil.konvergen = False
        hasil.pesan += f" f(akar) tidak dapat dihitung: {err}"
        return hasil

    if hasil.konvergen and not akar_valid(hasil.fakar, s.fa, s.fb):
        hasil.konvergen = False
        hasil.pesan = (
            f"Iterasi berhenti di x = {hasil.akar:.8g} tetapi |f(x)| = "
            f"{abs(hasil.fakar):.3e} masih besar; kemungkinan titik singular/"
            "diskontinu, bukan akar sebenarnya."
        )
    elif hasil.konvergen and not (min(s.a, s.b) - 1e-9 <= hasil.akar <= max(s.a, s.b) + 1e-9):
        hasil.catatan.append(
            f"Akar x = {hasil.akar:.8g} berada di luar selang [{s.a:.6g}, {s.b:.6g}] "
            "(metode terbuka dapat berpindah ke akar lain)."
        )
    return hasil


def gagal(hasil: HasilMetode, pesan: str) -> HasilMetode:
    hasil.konvergen = False
    hasil.pesan = pesan
    if hasil.baris:
        hasil.akar = hasil.baris[-1][1]
        hasil.fakar = hasil.baris[-1][2]
    return hasil


def hasil_akar_eksak(nama: str, persamaan: List[str], s) -> HasilMetode:
    return HasilMetode(
        nama=nama,
        persamaan_aktif=persamaan,
        tebakan=f"Akar eksak pada x = {s.a:.10g}",
        baris=[(0, s.a, s.fa, None)],
        akar=s.a,
        fakar=s.fa,
        jumlah_iterasi=0,
        konvergen=True,
        pesan="Akar eksak ditemukan saat lokalisasi (f(x) = 0), tidak perlu iterasi.",
    )


# ----------------------------------------------------------------------------
# Kelima metode
# ----------------------------------------------------------------------------
def _persamaan_dasar(p) -> List[str]:
    return [f"f(x) = {p.expr}"]


def metode_bagi_dua(p, s) -> HasilMetode:
    nama = "BAGI DUA (BISECTION)"
    persamaan = _persamaan_dasar(p) + ["c = (a + b) / 2"]
    if s.tepat:
        return hasil_akar_eksak(nama, persamaan, s)

    h = HasilMetode(nama, persamaan, f"Selang awal [a, b] = [{s.a:.6g}, {s.b:.6g}]")
    try:
        akar, tabel, ok, pesan = mod_bagi_dua.bagi_dua(p.f, s.a, s.b, TOLERANSI, TANPA_BATAS)
    except ArithmeticError as err:
        return gagal(h, f"Perhitungan berhenti karena galat numerik: {err}")

    h.baris = [(r[0], r[3], r[6], r[7]) for r in tabel]
    h.jumlah_iterasi = len(tabel)
    h.akar, h.konvergen, h.pesan = akar, ok, pesan
    return selesaikan(h, p, s)


def metode_posisi_palsu(p, s) -> HasilMetode:
    nama = "POSISI PALSU (REGULA FALSI)"
    persamaan = _persamaan_dasar(p) + ["c = b - f(b) * (b - a) / (f(b) - f(a))"]
    if s.tepat:
        return hasil_akar_eksak(nama, persamaan, s)

    h = HasilMetode(nama, persamaan, f"Selang awal [a, b] = [{s.a:.6g}, {s.b:.6g}]")
    try:
        akar, tabel, ok, pesan = mod_posisi_palsu.posisi_palsu(p.f, s.a, s.b, TOLERANSI, TANPA_BATAS)
    except ArithmeticError as err:
        return gagal(h, f"Perhitungan berhenti karena galat numerik: {err}")

    h.baris = [(r[0], r[3], r[6], r[7]) for r in tabel]
    h.jumlah_iterasi = len(tabel)
    h.akar, h.konvergen, h.pesan = akar, ok, pesan
    return selesaikan(h, p, s)


def metode_newton_raphson(p, s) -> HasilMetode:
    nama = "NEWTON-RAPHSON"
    persamaan = _persamaan_dasar(p) + [
        f"f'(x) = {p.turunan}",
        "x(n+1) = x(n) - f(x(n)) / f'(x(n))",
    ]
    if s.tepat:
        return hasil_akar_eksak(nama, persamaan, s)

    h = HasilMetode(nama, persamaan, f"Tebakan awal x0 = {s.x0:.6g} (titik tengah selang)")
    xn = s.x0
    penjaga = PenjagaIterasi(p.f)
    try:
        fx = p.f(xn)
    except ArithmeticError as err:
        return gagal(h, f"f(x0) tidak terdefinisi: {err}")
    h.baris.append((0, xn, fx, None))

    i = 0
    while True:
        i += 1
        try:
            dfx = p.df(xn)
            if abs(dfx) < 1e-14:
                return gagal(h, f"f'({xn:.6g}) = 0, Newton-Raphson tidak dapat dilanjutkan.")
            x_baru = xn - fx / dfx
            f_baru = p.f(x_baru)
            penjaga.periksa(x_baru, f_baru)
        except ArithmeticError as err:       # termasuk IterasiTerhenti
            return gagal(h, f"Iterasi berhenti pada langkah ke-{i}: {err}")

        galat = abs(x_baru - xn)
        h.baris.append((i, x_baru, f_baru, galat))
        h.jumlah_iterasi = i

        if galat < TOLERANSI or abs(f_baru) < TOLERANSI:
            h.akar, h.konvergen = x_baru, True
            h.pesan = f"Konvergen setelah {i} iterasi."
            return selesaikan(h, p, s)
        xn, fx = x_baru, f_baru


def metode_secant(p, s) -> HasilMetode:
    nama = "SECANT (TALIBUSUR)"
    persamaan = _persamaan_dasar(p) + [
        "x(n+1) = x(n) - f(x(n)) * (x(n) - x(n-1)) / (f(x(n)) - f(x(n-1)))"
    ]
    if s.tepat:
        return hasil_akar_eksak(nama, persamaan, s)

    x0, x1 = s.tebakan_secant
    h = HasilMetode(nama, persamaan,
                    f"Dua tebakan awal x0 = {x0:.6g}, x1 = {x1:.6g} (ujung selang)")
    penjaga = PenjagaIterasi(p.f)
    try:
        f0, f1 = p.f(x0), p.f(x1)
    except ArithmeticError as err:
        return gagal(h, f"Nilai fungsi di tebakan awal tidak terdefinisi: {err}")
    h.baris.append((0, x0, f0, None))
    h.baris.append((1, x1, f1, abs(x1 - x0)))

    if abs(f0) < TOLERANSI or abs(f1) < TOLERANSI:
        h.akar = x0 if abs(f0) <= abs(f1) else x1
        h.konvergen, h.pesan = True, "Tebakan awal sudah memenuhi toleransi."
        return selesaikan(h, p, s)

    i = 1
    while True:
        i += 1
        try:
            penyebut = f1 - f0
            if penyebut == 0:
                return gagal(h, "f(x(n)) = f(x(n-1)): pembagian dengan nol, secant tidak dapat dilanjutkan.")
            x2 = x1 - f1 * (x1 - x0) / penyebut
            f2 = p.f(x2)
            penjaga.periksa(x2, f2)
        except (ArithmeticError, OverflowError) as err:
            return gagal(h, f"Iterasi berhenti pada langkah ke-{i}: {err}")

        galat = abs(x2 - x1)
        h.baris.append((i, x2, f2, galat))
        h.jumlah_iterasi = i - 1          # dua baris awal adalah tebakan, bukan iterasi

        if galat < TOLERANSI or abs(f2) < TOLERANSI:
            h.akar, h.konvergen = x2, True
            h.pesan = f"Konvergen setelah {h.jumlah_iterasi} iterasi."
            return selesaikan(h, p, s)
        x0, f0, x1, f1 = x1, f1, x2, f2


def metode_titik_tetap(p, s) -> HasilMetode:
    nama = "ITERASI TITIK TETAP"
    dasar = _persamaan_dasar(p)
    if s.tepat:
        return hasil_akar_eksak(nama, dasar + ["x(n+1) = g(x(n))"], s)

    x0 = s.x0
    try:
        kandidat = modul_input.usulkan_g(p, x0)
    except Exception as err:                      # sympy bisa gagal pada ekspresi aneh
        h = HasilMetode(nama, dasar + ["x(n+1) = g(x(n))"], f"Tebakan awal x0 = {x0:.6g}")
        return gagal(h, f"Gagal menyusun fungsi iterasi g(x): {err}")

    percobaan: List[HasilMetode] = []
    for fg in kandidat:
        persamaan = dasar + [f"g(x) = {fg.expr}", "x(n+1) = g(x(n))"]
        try:
            dg0 = f"{abs(fg.dg(x0)):.4f}"
        except ArithmeticError:
            dg0 = "tak terdefinisi"
        h = HasilMetode(nama, persamaan,
                        f"Tebakan awal x0 = {x0:.6g} (titik tengah selang), |g'(x0)| = {dg0}")
        penjaga = PenjagaIterasi(p.f)

        def g_terjaga(x, fg=fg, penjaga=penjaga):
            penjaga.periksa(x)                    # IterasiTerhenti = ArithmeticError
            return fg.g(x)

        akar, tabel, ok, pesan = mod_titik_tetap.iterasi_titik_tetap(
            f=p.f, g=g_terjaga, dg=fg.dg, x0=x0,
            toleransi=TOLERANSI, maks_iterasi=TANPA_BATAS,
        )
        try:
            f0 = p.f(x0)
        except ArithmeticError:
            f0 = None
        h.baris = [(0, x0, f0, None)] + [(r[0], r[2], r[4], r[5]) for r in tabel]
        h.jumlah_iterasi = len(tabel)
        h.akar, h.konvergen, h.pesan = akar, ok, pesan.replace("\n", " ")
        if h.akar is None and tabel:
            h.akar, h.fakar = tabel[-1][2], tabel[-1][4]
        selesaikan(h, p, s)
        percobaan.append(h)
        if h.konvergen:
            if len(percobaan) > 1:
                h.catatan.append(
                    f"{len(percobaan) - 1} bentuk g(x) lain dicoba lebih dulu dan tidak konvergen."
                )
            return h

    # tidak ada kandidat yang konvergen: tampilkan percobaan pertama (|g'| terkecil)
    h = percobaan[0]
    h.catatan.append(
        f"Seluruh {len(percobaan)} kandidat g(x) otomatis dicoba dan tidak ada yang konvergen."
    )
    return h


METODE = [
    ("Bagi Dua (Bisection)", metode_bagi_dua),
    ("Posisi Palsu (Regula Falsi)", metode_posisi_palsu),
    ("Newton-Raphson", metode_newton_raphson),
    ("Secant (Talibusur)", metode_secant),
    ("Iterasi Titik Tetap", metode_titik_tetap),
]


def jalankan_aman(fungsi_metode, p, s) -> HasilMetode:
    """Pastikan galat tak terduga tidak membuat program berhenti."""
    try:
        return fungsi_metode(p, s)
    except KeyboardInterrupt:
        raise
    except Exception as err:
        h = HasilMetode("(metode)", [], "")
        return gagal(h, f"Terjadi galat tak terduga: {type(err).__name__}: {err}")


# ----------------------------------------------------------------------------
# Tampilan
# ----------------------------------------------------------------------------
def cetak_tabel_iterasi(baris: List[Tuple]) -> None:
    kepala = ("Iter", "Hampiran akar x", "f(x)", "Galat")
    lebar = (6, 20, 16, 14)
    judul = " ".join(f"{k:>{w}}" for k, w in zip(kepala, lebar))
    print(judul)
    print("-" * len(judul))
    for it, x, fx, galat in baris:
        print(
            f"{it:>{lebar[0]}} "
            f"{x:>{lebar[1]}.10f} "
            f"{fmt(fx, '.6e'):>{lebar[2]}} "
            f"{fmt(galat, '.3e'):>{lebar[3]}}"
        )


def cetak_hasil_selang(h: HasilMetode, no: int, total: int, s) -> None:
    print()
    garis("-")
    if s.tepat:
        print(f"SELANG {no}/{total}  |  akar eksak di x = {s.a:.8g}")
    else:
        print(f"SELANG {no}/{total}  |  [{s.a:.6g}, {s.b:.6g}]   "
              f"f(a) = {s.fa:.3e}   f(b) = {s.fb:.3e}")
    garis("-")
    print("Persamaan aktif :")
    for baris in h.persamaan_aktif:
        print(f"   {baris}")
    print(f"Tebakan awal    : {h.tebakan}")
    print()
    if h.baris:
        cetak_tabel_iterasi(h.baris)
        print()
    print(f"Hampiran akar   : {'-' if h.akar is None else format(h.akar, '.10f')}")
    print(f"f(akar)         : {fmt(h.fakar, '.6e')}")
    print(f"Jumlah iterasi  : {h.jumlah_iterasi}")
    print(f"Konvergen       : {'YA' if h.konvergen else 'TIDAK'}")
    print(f"Keterangan      : {h.pesan}")
    for c in h.catatan:
        print(f"Catatan         : {c}")


def tampilkan_metode(indeks: int, p, daftar) -> None:
    nama_menu, fungsi_metode = METODE[indeks]
    print()
    garis()
    print(f"METODE {nama_menu.upper()}  -  {len(daftar)} selang hasil lokalisasi")
    garis()
    print(f"Toleransi: {TOLERANSI:g}   |   Batas iterasi: tidak ada (berhenti saat hasil ditemukan)")

    jumlah_ok = 0
    for no, s in enumerate(daftar, start=1):
        h = jalankan_aman(fungsi_metode, p, s)
        cetak_hasil_selang(h, no, len(daftar), s)
        jumlah_ok += h.konvergen

    print()
    garis()
    print(f"Ringkasan: {jumlah_ok} dari {len(daftar)} selang konvergen dengan metode {nama_menu}.")
    garis()


def tampilkan_perbandingan(p, daftar) -> None:
    print()
    garis()
    print("PERBANDINGAN KELIMA METODE")
    garis()
    print(f"Toleransi: {TOLERANSI:g}   |   Batas iterasi: tidak ada")

    for no, s in enumerate(daftar, start=1):
        print()
        if s.tepat:
            print(f"SELANG {no}/{len(daftar)}  |  akar eksak di x = {s.a:.8g}")
        else:
            print(f"SELANG {no}/{len(daftar)}  |  [{s.a:.6g}, {s.b:.6g}]")
        kepala = ("Metode", "Hampiran akar", "f(akar)", "Iterasi", "Konvergen")
        lebar = (30, 17, 14, 8, 10)
        judul = " ".join(f"{k:<{lebar[0]}}" if i == 0 else f"{k:>{lebar[i]}}"
                         for i, k in enumerate(kepala))
        print(judul)
        print("-" * len(judul))

        hasil_semua = []
        for nama_menu, fungsi_metode in METODE:
            h = jalankan_aman(fungsi_metode, p, s)
            hasil_semua.append((nama_menu, h))
            akar_str = "-" if h.akar is None else f"{h.akar:.10f}"
            print(
                f"{nama_menu:<{lebar[0]}} "
                f"{akar_str:>{lebar[1]}} "
                f"{fmt(h.fakar, '.3e'):>{lebar[2]}} "
                f"{h.jumlah_iterasi:>{lebar[3]}} "
                f"{'YA' if h.konvergen else 'TIDAK':>{lebar[4]}}"
            )

        konv = [(n, h) for n, h in hasil_semua if h.konvergen]
        if not konv:
            print("-> Tidak ada metode yang konvergen pada selang ini.")
            for n, h in hasil_semua:
                print(f"   * {n}: {h.pesan}")
        else:
            if not s.tepat:
                tercepat = min(h.jumlah_iterasi for _, h in konv)
                nama_cepat = ", ".join(n for n, h in konv if h.jumlah_iterasi == tercepat)
                print(f"-> Iterasi paling sedikit: {nama_cepat} ({tercepat} iterasi).")
            gagal_list = [n for n, h in hasil_semua if not h.konvergen]
            if gagal_list:
                print(f"-> Tidak konvergen: {', '.join(gagal_list)}.")
    print()
    garis()


# ----------------------------------------------------------------------------
# Langkah 1 & 2: input fungsi dan lokalisasi otomatis
# ----------------------------------------------------------------------------
def input_fungsi():
    print("\nMasukkan fungsi f(x) (variabel x). Contoh: e^x - 5x   |   x^3 - 2x - 5   |   cos(x) = x")
    while True:
        teks = tanya("f(x) = ")
        try:
            p = modul_input.parse_persamaan(teks)
        except ParserError as err:
            print(f"  [ERROR] {err}")
            continue
        except Exception as err:
            print(f"  [ERROR] Persamaan tidak dapat diproses: {err}")
            continue
        print(f"  Terbaca: {p}")
        return p


def lokalisasi_otomatis(p):
    """Mencoba beberapa rentang/step sampai selang ditemukan."""
    semua_tak_terdefinisi = True
    for x_min, x_max, step in TAHAP_LOKALISASI:
        try:
            daftar, tabel, ditemukan, pesan = mod_lokalisasi.lokalisasi_akar(p, x_min, x_max, step)
        except Exception as err:
            print(f"  [ERROR] Lokalisasi gagal pada [{x_min:g}, {x_max:g}]: {err}")
            continue
        if any(baris[2] is not None for baris in tabel):
            semua_tak_terdefinisi = False
        if ditemukan:
            return daftar, (x_min, x_max, step), pesan, tabel      # <-- tambah tabel
    if semua_tak_terdefinisi:
        return [], None, "Fungsi tidak terdefinisi (bukan bilangan real) di seluruh rentang yang diperiksa.", []
    ujung = TAHAP_LOKALISASI[-1]
    return [], None, (
        f"Tidak ditemukan perubahan tanda hingga rentang [{ujung[0]:g}, {ujung[1]:g}] "
        "(kemungkinan fungsi tidak punya akar real, atau akarnya berupa akar kembar/singgung sumbu x)."
    ), []                                                          # <-- tambah []


def tampilkan_lokalisasi(daftar, tahap, tabel) -> None:
    print()
    garis()
    print("HASIL LOKALISASI AKAR OTOMATIS")
    garis()
    print(f"Rentang diperiksa : [{tahap[0]:g}, {tahap[1]:g}] dengan langkah {tahap[2]:g}")
    print("\n--- Tabel Iterasi Lokalisasi (Metode Tabulasi) ---")
    mod_lokalisasi.cetak_tabel(tabel)
    mod_lokalisasi.cetak_daftar_selang(daftar)


# ----------------------------------------------------------------------------
# Menu
# ----------------------------------------------------------------------------
def cetak_menu() -> None:
    print()
    garis()
    print("MENU PILIHAN METODE")
    garis()
    for i, (nama, _) in enumerate(METODE, start=1):
        print(f"  {i}. {nama}")
    print("  6. Perbandingan kelima metode")
    print("  7. Ganti fungsi (input fungsi baru)")
    print("  0. Keluar")


def menu_utama(p, daftar) -> bool:
    """Mengembalikan True bila pengguna ingin mengganti fungsi, False bila keluar."""
    while True:
        cetak_menu()
        pilihan = tanya("Pilih menu (0-7): ").strip()

        if pilihan == "":
            print("  [ERROR] Pilihan tidak boleh kosong. Ketik angka 0 sampai 7.")
            continue
        if not pilihan.isdigit():
            print(f"  [ERROR] '{pilihan}' bukan angka. Ketik angka 0 sampai 7.")
            continue

        nomor = int(pilihan)
        if nomor == 0:
            return False
        if nomor == 7:
            return True
        if not 1 <= nomor <= 6:
            print(f"  [ERROR] Menu {nomor} tidak tersedia. Pilih 0 sampai 7.")
            continue

        try:
            if nomor == 6:
                tampilkan_perbandingan(p, daftar)
            else:
                tampilkan_metode(nomor - 1, p, daftar)
        except KeyboardInterrupt:
            print("\n  Perhitungan dihentikan oleh pengguna. Kembali ke menu.")


def main() -> None:
    print("=" * LEBAR)
    print("PENCARIAN AKAR PERSAMAAN NON-LINEAR".center(LEBAR))
    print("Bagi Dua | Posisi Palsu | Newton-Raphson | Secant | Titik Tetap".center(LEBAR))
    print("=" * LEBAR)

    try:
        while True:
            p = input_fungsi()
            print("\nMelakukan lokalisasi akar otomatis ...")
            daftar, tahap, pesan, tabel_lokalisasi = lokalisasi_otomatis(p)

            if not daftar:
                print(f"\n[PERINGATAN] {pesan}")
                print("Silakan masukkan fungsi lain.")
                continue

            tampilkan_lokalisasi(daftar, tahap, tabel_lokalisasi)
            if not menu_utama(p, daftar):
                break
    except KeluarProgram:
        pass

    print("\nTerima kasih telah menggunakan program. Program selesai.")


if __name__ == "__main__":
    main()
