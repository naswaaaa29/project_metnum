import ast
import math

OPERATORS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.Pow: lambda a, b: a ** b,
    ast.Mod: lambda a, b: a % b
}

FUNCTIONS = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "exp": math.exp,
    "log": math.log,
    "ln": math.log,
    "log10": math.log10,
    "sqrt": math.sqrt,
    "abs": abs
}

CONSTANTS = {
    "pi": math.pi,
    "e": math.e
}

def hitung_ekspresi(node, x):

    if isinstance(node, ast.Expression):
        return hitung_ekspresi(node.body, x)

    elif isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        raise ValueError("Konstanta tidak valid.")

    elif isinstance(node, ast.Name):
        if node.id == "x":
            return x
        elif node.id in CONSTANTS:
            return CONSTANTS[node.id]
        raise ValueError(f"Variabel '{node.id}' tidak dikenal.")

    elif isinstance(node, ast.BinOp):
        operator = type(node.op)

        if operator not in OPERATORS:
            raise ValueError("Operator tidak didukung.")

        kiri = hitung_ekspresi(node.left, x)
        kanan = hitung_ekspresi(node.right, x)

        return OPERATORS[operator](kiri, kanan)

    elif isinstance(node, ast.UnaryOp):
        nilai = hitung_ekspresi(node.operand, x)

        if isinstance(node.op, ast.USub):
            return -nilai
        elif isinstance(node.op, ast.UAdd):
            return nilai

        raise ValueError("Operator tidak didukung.")

    elif isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise ValueError("Format fungsi tidak valid.")

        nama = node.func.id

        if nama not in FUNCTIONS:
            raise ValueError(f"Fungsi '{nama}' tidak dikenal.")

        if node.keywords:
            raise ValueError("Argumen fungsi tidak valid.")

        argumen = [
            hitung_ekspresi(arg, x)
            for arg in node.args
        ]

        return FUNCTIONS[nama](*argumen)

    else:
        raise ValueError("Format persamaan tidak valid.")


def buat_fungsi(ekspresi):

    try:
        pohon = ast.parse(ekspresi, mode="eval")
    except SyntaxError:
        raise ValueError("Format persamaan tidak valid.")

    def f(x):
        hasil = hitung_ekspresi(pohon, x)

        if not isinstance(hasil, (int, float)):
            raise ValueError("Hasil bukan bilangan real.")

        hasil = float(hasil)

        if not math.isfinite(hasil):
            raise ValueError("Hasil perhitungan tidak valid.")

        return hasil

    return f

def input_angka(pesan):

    while True:
        try:
            nilai = float(input(pesan).replace(",", "."))

            if not math.isfinite(nilai):
                print("Masukkan angka yang valid!")
                continue

            return nilai

        except ValueError:
            print("Input harus berupa angka!")

def metode_secant(f, x0, x1, toleransi, max_iterasi):

    f0 = f(x0)
    f1 = f(x1)

    print("\n" + "=" * 65)
    print("                  PROSES ITERASI")
    print("=" * 65)

    print(f"{'Iterasi':<12}{'x':<25}{'f(x)':<25}")
    print("-" * 65)

    print(f"{0:<12}{x0:<25.10f}{f0:<25.10f}")
    print(f"{1:<12}{x1:<25.10f}{f1:<25.10f}")

    if abs(f0) <= toleransi:
        return x0, f0, 0, True

    if abs(f1) <= toleransi:
        return x1, f1, 0, True

    for i in range(1, max_iterasi + 1):

        penyebut = f1 - f0

        if penyebut == 0:
            print("\nPembagian dengan nol! Iterasi dihentikan.")
            return x1, f1, i - 1, False

        x2 = x1 - (f1 * (x1 - x0)) / penyebut

        if not math.isfinite(x2):
            print("\nNilai iterasi tidak valid!")
            return x1, f1, i - 1, False

        f2 = f(x2)

        print(f"{i + 1:<12}{x2:<25.10f}{f2:<25.10f}")

        if abs(f2) <= toleransi:
            return x2, f2, i, True

        x0, f0 = x1, f1
        x1, f1 = x2, f2

    return x1, f1, max_iterasi, False

def menu_secant():

    print("\n" + "=" * 65)
    print("       PROGRAM PENCARIAN AKAR PERSAMAAN NONLINEAR")
    print("              METODE TALIBUSUR / SECANT")
    print("=" * 65)

    try:
        print("\nContoh persamaan: x**2 - 5*x + 6")
        print("Gunakan tanda * untuk perkalian.")
        print("Gunakan ** untuk pangkat.")

        persamaan = input("\nMasukkan persamaan f(x) = ")

        f = buat_fungsi(persamaan)

        # Input parameter
        print("\n--- INPUT PARAMETER ---")

        x0 = input_angka("Masukkan nilai awal x0 : ")
        x1 = input_angka("Masukkan nilai awal x1 : ")

        if x0 == x1:
            raise ValueError("Nilai x0 dan x1 harus berbeda.")

        toleransi = input_angka("Masukkan toleransi   : ")

        if toleransi <= 0:
            raise ValueError("Toleransi harus lebih besar dari 0.")

        max_iterasi = int(
            input("Masukkan iterasi maksimum : ")
        )

        if max_iterasi <= 0:
            raise ValueError("Iterasi maksimum harus positif.")

        akar, nilai_f, iterasi, berhasil = metode_secant(
            f, x0, x1, toleransi, max_iterasi
        )

        print("\n" + "=" * 65)
        print("                    HASIL PERHITUNGAN")
        print("=" * 65)

        print(f"Persamaan        : f(x) = {persamaan}")
        print(f"Akar pendekatan  : {akar:.10f}")
        print(f"Nilai f(x)       : {nilai_f:.10f}")
        print(f"Jumlah iterasi   : {iterasi}")

        if berhasil:
            print("Status           : Akar berhasil ditemukan!")
        else:
            print("Status           : Konvergensi belum tercapai.")

    except (ValueError, ArithmeticError, OverflowError) as error:
        print(f"\nTerjadi kesalahan: {error}")

if __name__ == "__main__":

    while True:

        menu_secant()

        if input("\nCari akar lagi? (y/n): ").strip().lower() != "y":
            print("\nTerima kasih telah menggunakan program!")
            print("Program selesai.")
            break
'