"""
Router — menentukan apakah query user butuh RAG (informasi/kebijakan)
atau tool call (aksi spesifik, misal cek status tiket).
"""

import asyncio
import os
import re
from dotenv import load_dotenv
from google import genai

from app.rag import answer_from_knowledge_base
from app.tools import get_ticket_status

load_dotenv()

GENERATION_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
_client = None


def _get_client() -> genai.Client:
    """Inisialisasi Gemini Client untuk klasifikasi intent."""
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY tidak ditemukan. Pastikan sudah diisi di file .env."
            )
        _client = genai.Client(api_key=api_key)
    return _client


def extract_ticket_id(query: str) -> str:
    """
    Mengekstrak ticket_id berformat 'TICKET-XXXX' dari teks query user.
    Mendukung variasi penulisan seperti 'TICKET-0005', 'ticket-0005', atau 'ticket 0005'.
    """
    if not query:
        return ""
    match = re.search(r"\bTICKET[-\s_]?(\d+)\b", query, flags=re.IGNORECASE)
    if match:
        return f"TICKET-{match.group(1)}"
    return ""


def _fallback_intent_detection(query: str) -> str:
    """Fallback klasifikasi berbasis keyword apabila respons LLM tidak standar."""
    q_lower = query.lower()
    if (
        re.search(r"\bticket[-\s_]?\d+\b", q_lower)
        or "status tiket" in q_lower
        or "cek tiket" in q_lower
    ):
        return "ticket_status"

    faq_keywords = [
        "cuti", "absen", "sakit", "vpn", "password", "login", "laptop",
        "software", "resign", "onboarding", "gaji", "payroll", "rekening",
        "asuransi", "reimburse", "reimbursement", "hybrid", "jam kerja",
        "lembur", "melahirkan", "slack", "google meet", "workspace", "akses",
        "perangkat", "it support", "hr",
    ]
    if any(kw in q_lower for kw in faq_keywords):
        return "faq"

    return "unknown"


async def detect_intent(query: str) -> str:
    """
    Menentukan intent dari query user menggunakan Gemini LLM:
      - "faq"           -> pertanyaan informasi/kebijakan, arahkan ke RAG
      - "ticket_status" -> permintaan cek status tiket, arahkan ke tool call
      - "unknown"       -> pertanyaan ambigu atau di luar cakupan helpdesk
    """
    prompt = f"""Kamu adalah router classifier untuk sistem AI IT & HR Helpdesk internal perusahaan.
Tugasmu adalah mengklasifikasikan pertanyaan user ke dalam TEPAT SATU dari tiga kategori berikut:
1. faq -> Pertanyaan informasi, aturan, prosedur, atau kebijakan perusahaan (contoh: jatah cuti, cara reset password VPN, prosedur izin sakit, klaim reimbursement, kebijakan WFH/hybrid, permintaan laptop baru, slip gaji, tools kerja).
2. ticket_status -> Permintaan untuk mengecek status, progres, atau perkembangan tiket bantuan IT/HR tertentu (contoh: "apa status tiket TICKET-0005 saya?", "cek tiket TICKET-0042", "bagaimana kelanjutan tiket saya?").
3. unknown -> Pertanyaan atau pernyataan yang ambigu, tidak jelas maksudnya, atau sama sekali di luar cakupan layanan IT & HR Helpdesk perusahaan (contoh: tanya cuaca, rekomendasi makanan, berita olahraga, tebak-tebakan).

Jawab HANYA dengan satu kata persis: faq, ticket_status, atau unknown. Tanpa tanda baca atau penjelasan tambahan.

Pertanyaan user: {query}
Kategori:"""

    try:
        client = _get_client()
        response = await asyncio.to_thread(
            client.models.generate_content,
            model=GENERATION_MODEL,
            contents=prompt,
        )
        raw_intent = response.text.strip().lower()
        clean_intent = re.sub(r"[^a-z_]", "", raw_intent)

        if clean_intent in {"faq", "ticket_status", "unknown"}:
            return clean_intent
        return _fallback_intent_detection(query)
    except Exception:
        return _fallback_intent_detection(query)


async def handle_query(query: str) -> dict:
    """
    Fungsi utama yang dipanggil oleh endpoint /ask.
    Menjalankan intent detection, lalu merutekan ke RAG atau tool call yang sesuai.
    """
    intent = await detect_intent(query)

    if intent == "ticket_status":
        ticket_id = extract_ticket_id(query)
        data = get_ticket_status(ticket_id)
        return {"status": "success", "intent": "ticket_status", "data": data}

    elif intent == "faq":
        data = await answer_from_knowledge_base(query)
        return {"status": "success", "intent": "faq", "data": data}

    else:
        return {
            "status": "error",
            "intent": "unknown",
            "data": (
                "Maaf, saya tidak memahami permintaan Anda atau pertanyaan tersebut berada di luar "
                "cakupan layanan IT & HR Helpdesk perusahaan. Saya dapat membantu menjawab pertanyaan "
                "seputar kebijakan IT/HR atau mengecek status tiket Anda (contoh: TICKET-0001)."
            ),
        }