
# Chatbot API

Dokumentasi singkat untuk proyek Chatbot API ini. README ini menjelaskan cara instalasi, desain database, dependensi, model LLM yang dipakai, pertanyaan yang bisa dijawab, dan daftar tool call yang didukung.

## 1. Cara instalasi & requirement pada environment local

1) Buat virtual environment dan aktifkan:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2) Install dependency:

```bash
pip install -r requirements.txt
```

3) Buat file `.env` di root (contoh values):

```
DB_HOST=localhost
DB_PORT=5432
DB_USER=postgres
DB_PASSWORD=password
DB_NAME=chatbot
DB_SSL_MODE=disable

# Ollama (opsional) jika pakai Ollama local
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
```

4) Inisialisasi database pada postgreSQL (menggunakan Alembic):

```bash
# Buat migration otomatis berdasarkan model
alembic revision --autogenerate -m "create tables"
# Terapkan migration ke DB
alembic upgrade head
```

5) Jalankan aplikasi:

```bash
uvicorn main:app --reload --port 8000
```

API akan tersedia di http://127.0.0.1:8000 dan dokumentasi Swagger di /docs.

## 2. Desain database

Tabel utama yang digunakan:

- `conversations`
    - `id` (int, PK)
    - `session_id` (string, index) — id sesi percakapan
    - `user_message` (text)
    - `bot_response` (text)
    - `tool_used` (string, nullable)
    - `tool_result` (text, nullable)
    - `created_at` (timestamp)

- `orders`
- `orders`
    - `id` (int, PK)
    - `order_number` (string, unique)
    - `customer_name` (string)
    - `status` (string)
    - `product_id` (int, FK -> `products.id`) — reference ke tabel `products`
    - `created_at`, `updated_at` (timestamps)

- `products`
    - `id` (int, PK)
    - `name` (string, unique)
    - `description` (text)
    - `features` (text)
    - `warranty_period` (string)
    - `warranty_process` (text)
    - `created_at` (timestamp)

Relasi: desain sederhana — `orders.product` menyimpan nama produk (string). Tidak ada foreign key eksplisit di schema saat ini.

Lokasi model: `models/chatbot/chatbot_model.py`.

Catatan: struktur sekarang menggunakan foreign key `orders.product_id` yang mengacu ke `products.id`. Jika Anda memigrasikan schema dari versi sebelumnya, lihat bagian Migrasi Alembic di bawah.

## 3. List Library dan framework yang digunakan

- fastapi — web framework
- uvicorn — ASGI server
- SQLAlchemy — ORM
- alembic — migration tool
- pydantic — request/response models
- psycopg2-binary — PostgreSQL driver
- requests — http client (dipakai untuk memanggil Ollama atau layanan lain)
- python-dotenv — load `.env`

Daftar lengkap ada di `requirements.txt`.

## 4. Model LLM yang digunakan

Proyek ini menggunakan adapter `OllamaLLM` di `core/chatbot/llm_pipeline.py`.
Default: model `llama3.2:3b` pada server Ollama lokal dengan base URL `http://localhost:11434`.

Anda dapat mengubah model / endpoint lewat environment variables:

- `OLLAMA_BASE_URL` — URL layanan Ollama
- `OLLAMA_MODEL` — nama model yang akan direquest

Jika Anda tidak menjalankan Ollama lokal, ubah pipeline atau implementasikan adapter untuk OpenAI atau model lain.

## 5. Daftar pertanyaan yang dapat dijawab

Chatbot sekarang mendukung kombinasi jawaban berbasis LLM dan tindakan deterministik (tool calls) untuk memastikan informasi yang akurat. Berikut jenis pertanyaan/perintah yang dapat Anda gunakan beserta contoh pesan:

- Membuat pesanan (order)
    - Contoh: "Saya mau order Laptop Pro X1" 
    - Perilaku: pipeline dapat mengekstrak intent `create_order` dan service akan membuat entri `orders` di DB (tool `create_order:<PRODUCT_NAME>`). Response akan mengembalikan konfirmasi dan `order_number`.

- Melihat daftar pesanan di sesi percakapan (list orders)
    - Contoh: "Order apa saja yang saya buat?" 
    - Perilaku: service menjalankan handler deterministik yang mengembalikan semua order yang dibuat selama `session_id` tersebut (tanpa bergantung pada LLM untuk enumerasi).

- Melihat daftar produk yang tersedia (list products)
    - Contoh chat: "Tunjukkan daftar produk" atau "produk apa saja yang tersedia?"
    - Perilaku: service akan mengembalikan daftar produk dari tabel `products` (tool/internal handler) sehingga hasilnya akurat.

- Menanyakan spesifikasi / fitur suatu produk (product specs)
    - Contoh: "Apa spesifikasi Laptop Pro X1?" atau "Fitur Smartphone Y2 apa saja?"
    - Perilaku: pipeline akan memicu `get_product_info:<PRODUCT_NAME>` dan service mengembalikan deskripsi, fitur, dan informasi garansi dari tabel `products`.

- Menanyakan status pesanan tertentu (order status)
    - Contoh: "Apa status dari ORD001?" 
    - Perilaku: pipeline akan memicu `get_order_status:<ORDER_NUMBER>` untuk mengembalikan status, nama produk, dan informasi singkat lain dari DB.

Selain contoh di atas, chatbot tetap dapat menjawab pertanyaan customer-service umum yang tidak memerlukan akses DB. Untuk semua pertanyaan yang berhubungan dengan produk atau order, sistem lebih memprioritaskan hasil DB (deterministic handler/tool) agar menghindari halusinasi.


## 6. API endpoints (singkat)

- POST `/chatbot/chat`
    - Request JSON: `{ "session_id": "session123", "message": "..." }`
    - Response JSON: `ChatResponse { response, tool_used?, tool_result? }`

- GET `/chatbot/history/{session_id}`
    - Ambil riwayat percakapan (list) untuk `session_id`.
