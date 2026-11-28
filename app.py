from flask import Flask, jsonify, render_template, request

# Jika kamu sudah punya file .py terpisah (misal: tugas.py), kamu bisa mengimpornya:
# import tugas

app = Flask(__name__)


def jalankan_script(data_input):
    # --- MULAI KODE PYTHON KAMU DI SINI ---
    # Contoh proses: mengubah teks jadi huruf besar dan menghitung panjangnya
    teks_besar = data_input.upper()
    jumlah_huruf = len(data_input)
    hasil = f"Output: {teks_besar} (Panjang: {jumlah_huruf} karakter)"
    # --- SELESAI KODE PYTHON ---
    return hasil


# Menampilkan halaman HTML saat alamat dibuka
@app.route("/")
def halaman_utama():
    return render_template("index.html")


# Menerima perintah dari tombol HTML dan menjalankan Python
@app.route("/eksekusi", methods=["POST"])
def eksekusi():
    data = request.get_json()
    input_dari_html = data.get("input_user", "")

    # Menjalankan fungsi Python
    output_python = jalankan_script(input_dari_html)

    # Mengirimkan hasilnya kembali ke HTML
    return jsonify({"hasil": output_python})


if __name__ == "__main__":
    app.run(debug=True)