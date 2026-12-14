AI Engineering Bootcamp Batch 2
Nama: Satrio Adi Wibowo
Absen: AI-70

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
