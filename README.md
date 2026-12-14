# AI Engineering Bootcamp Batch 2
- Nama: Satrio Adi Wibowo
- Absen: AI-70

---

# IT Helpdesk Assistant — End-to-End RAG & AI Agent Development

Prototipe backend API internal berbasis **FastAPI**, **FAISS**, dan **Google Gemini API** untuk membantu tim People & IT Operations menangani pertanyaan kebijakan perusahaan (RAG) maupun pengecekan status tiket bantuan secara otomatis (Tool Calling) dalam satu sistem terpadu.

---

## 1. Problem Statement

### Objective
Membangun asisten AI internal berbasis backend API yang mampu mengurangi beban kerja repetitif tim People & IT Operations dengan menjawab pertanyaan kebijakan umum secara instan sekaligus mengambil data status tiket secara akurat, serta mengemasnya dalam container Docker agar siap diintegrasikan oleh tim infrastruktur.

### Dua Jenis Permintaan User
1. **Pertanyaan Informasi / Kebijakan (`intent: faq` -> RAG Path)**
   - Permintaan seputar aturan perusahaan, prosedur HR, maupun panduan teknis IT yang jawabannya tersedia pada dokumen knowledge base.
   - *Contoh:* `"Berapa jatah cuti tahunan karyawan tetap?"`, `"Bagaimana cara reset password VPN perusahaan?"`
2. **Permintaan Aksi / Data Spesifik (`intent: ticket_status` -> Tool Call Path)**
   - Permintaan pengecekan data transaksional spesifik berdasarkan ID tiket yang membutuhkan pencarian eksak (*exact lookup*) pada database tiket.
   - *Contoh:* `"Apa status tiket TICKET-0005 saya?"`, `"Cek tiket TICKET-0042"`

### Batasan dan Asumsi
- Knowledge base bersumber dari file statis `data/it_helpdesk_knowledge_base.csv` (31 entri FAQ) dan database tiket bersumber dari `data/mock_tickets.csv` (15 tiket).
- Sistem bersifat *stateless* per request (belum menyimpan riwayat percakapan multi-turn).
- Autentikasi user dan integrasi langsung ke sistem tiket produksi (seperti Jira/ServiceNow) belum diterapkan pada tahap prototipe ini.

---

## 2. Desain Workflow & Kriteria Routing

### Alur Sistem
```text
[User Query (POST /ask)]
          │
          ▼
[Router: detect_intent()]
          │
          ├─── intent == "faq" ───────────► [RAG: Semantic Search (FAISS) + Gemini LLM] ──► [JSON Response]
          │
          ├─── intent == "ticket_status" ─► [Extract ID + Tool: get_ticket_status()] ────► [JSON Response]
          │
          └─── intent == "unknown" ───────► [Fallback Out-of-Scope Message] ─────────────► [JSON Response]

```

## 3. Detail Eksekusi & Observasi per Skenario
### Skenario 1 — Pertanyaan Kebijakan HR (Jalur RAG)
Request Query: "Berapa jatah cuti tahunan karyawan tetap?"

Response Output:

status: "success"

intent: "faq"

data: "Halo! Jatah cuti tahunan untuk karyawan tetap adalah 12 hari, yang dapat diambil setelah masa kerja minimal 3 bulan..."

Observasi: Router berhasil mengklasifikasikan pertanyaan kebijakan HR sebagai faq dan meneruskannya ke modul RAG. Semantic search pada FAISS mengambil dokumen FAQ ID 1 secara akurat, dan LLM menyusun jawaban sesuai konteks tanpa halusinasi.

---

### Skenario 2 — Pertanyaan Panduan Teknis IT (Jalur RAG)
Request Query: "Bagaimana cara reset password VPN perusahaan?"

Response Output:

status: "success"

intent: "faq"

data: "Halo! Untuk melakukan reset password VPN perusahaan, Anda dapat mengikuti cara berikut: Reset password VPN dapat dilakukan mandiri melalui portal self-service IT, atau menghubungi tim IT Support jika akun terkunci."

Observasi: Router tepat mengarahkan pertanyaan prosedural teknis ke modul RAG. Sistem mengambil konteks dari FAQ ID 8 dan merangkum instruksi yang sesuai dengan dokumen knowledge base.

---

### Skenario 3 — Cek Status Tiket Valid (Jalur Tool Call)
Request Query: "Tolong cek status tiket TICKET-0005 saya"

Response Output:

status: "success"

intent: "ticket_status"

data: "Berikut informasi status tiket Anda:\n- ID Tiket: TICKET-0005\n- Nama Karyawan: Dedi Kurniawan\n- Kategori: Access\n- Subjek: Reset password VPN gagal terus\n- Status Saat Ini: Diproses\n- Pembaruan Terakhir: 2026-08-27"

Observasi: Router mendeteksi intent ticket_status, mengekstrak entitas TICKET-0005 menggunakan regex, dan memanggil get_ticket_status(). Data tiket berhasil ditemukan secara eksak dari data/mock_tickets.csv tanpa melalui pencarian semantik.

---

### Skenario 4 — Cek Status Tiket Tidak Terdaftar (Jalur Tool Call — Edge Case)
Request Query: "Apa status tiket TICKET-0042 saya?"

Response Output:

status: "success"

intent: "ticket_status"

data: "Tiket dengan ID 'TICKET-0042' tidak ditemukan dalam sistem kami. Mohon periksa kembali nomor tiket Anda atau hubungi tim IT Support."

Observasi: Router tetap mengarahkan permintaan ke jalur Tool Call (ticket_status) dan mengekstrak TICKET-0042 dengan benar. Ketika ID tidak ditemukan di mock_tickets.csv, fungsi get_ticket_status() menangani kondisi tersebut secara anggun (graceful) dengan pesan informatif tanpa menyebabkan aplikasi crash (HTTP 500).

---

### Skenario 5 — Query Ambigu / Di Luar Cakupan (Out-of-Scope Handling)
Request Query: "Berapa prediksi cuaca Jakarta besok?"

Response Output:

status: "error"

intent: "unknown"

data: "Maaf, saya tidak memahami permintaan Anda atau pertanyaan tersebut berada di luar cakupan layanan IT & HR Helpdesk perusahaan. Saya dapat membantu menjawab pertanyaan seputar kebijakan IT/HR atau mengecek status tiket Anda (contoh: TICKET-0001)."

Observasi: Router berhasil mengenali bahwa pertanyaan berada di luar domain layanan IT & HR Helpdesk sehingga tidak memaksakan pemanggilan RAG maupun Tool Call, melainkan mengembalikan respons penolakan yang sopan dan mengarahkan user pada cakupan layanan yang tersedia.

---

### Kesimpulan Pengujian
Seluruh 5 dari 5 skenario uji (100%) berhasil diarahkan oleh router ke komponen yang tepat (RAG, Tool Call, maupun Out-of-Scope Fallback) dan berjalan stabil di dalam container Docker.

---

### Keterbatasan Sistem yang Ditemukan
1. Pembangunan Index FAISS di Memori (In-Memory): Index vektor dibangun ulang setiap kali aplikasi atau container dimulai. Untuk skala dokumen ribuan halaman, index sebaiknya disimpan ke disk (faiss.write_index) atau menggunakan vector database terkelola.
2. Interaksi Satu Arah (Single-Turn): Sistem belum memiliki conversation memory untuk menyimpan konteks percakapan sebelumnya (misalnya jika user lupa menyebut ID tiket pada pesan pertama lalu mengirimkan nomor tiket pada pesan kedua).
3. Sumber Data CSV Statis: Data tiket dan kebijakan masih dibaca dari file CSV lokal. Pada implementasi produksi, tool call perlu dihubungkan ke REST API sistem ticketing internal (seperti Jira/ServiceNow) disertai validasi identitas karyawan.

---

## Struktur Repository & Kelengkapan Output
```text
├── app/
│   ├── __init__.py   # Inisialisasi package Python
│   ├── main.py       # Entry point FastAPI, startup lifespan FAISS, & endpoint /ask
│   ├── router.py     # Intent detection (Gemini LLM + fallback) & ekstraksi ticket_id
│   ├── rag.py        # Modul RAG: embedding, index FAISS, semantic search, & LLM answer
│   └── tools.py      # Modul tool call: pencarian status tiket pada mock_tickets.csv
├── data/
│   ├── it_helpdesk_knowledge_base.csv   # Knowledge base FAQ untuk RAG
│   └── mock_tickets.csv                 # Data mock tiket untuk tool call
├── .dockerignore     # Mengecualikan .env dan cache dari image Docker
├── .env.example      # Template environment variables (tanpa API key asli)
├── .gitignore        # Mencegah .env asli ter-commit ke GitHub
├── Dockerfile        # Konfigurasi container service API
├── requirements.txt  # Daftar dependensi Python
└── README.md         # Dokumentasi project & hasil pengujian
```

