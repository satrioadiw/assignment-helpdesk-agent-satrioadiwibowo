"""
Entry point aplikasi FastAPI — IT Helpdesk Assistant.

Alur endpoint utama:
  1. Menerima pertanyaan/permintaan dari user
  2. Meneruskan ke router (router.py) untuk menentukan intent
  3. Router memanggil RAG (rag.py) atau tool (tools.py) sesuai intent
  4. Mengembalikan response terstruktur ke client
"""

from contextlib import asynccontextmanager
import logging
from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel

load_dotenv()

from app.rag import build_index
from app.router import handle_query

logger = logging.getLogger("it_helpdesk_assistant")
logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Membangun index FAISS sekali saat aplikasi FastAPI mulai berjalan."""
    try:
        logger.info("Membangun index FAISS dari knowledge base saat startup...")
        build_index()
        logger.info("Index FAISS berhasil dibangun dan siap digunakan.")
    except Exception as exc:
        logger.warning(f"Index FAISS belum dapat dibangun saat startup: {exc}")
    yield


app = FastAPI(
    title="IT Helpdesk Assistant API",
    description="Backend API AI Helpdesk Assistant dengan integrasi RAG dan Tool Calling.",
    version="1.0.0",
    lifespan=lifespan,
)


class AskRequest(BaseModel):
    query: str


class AskResponse(BaseModel):
    status: str
    intent: str
    data: str


@app.get("/health")
async def health():
    """Endpoint sederhana untuk memastikan service berjalan."""
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest):
    """
    Endpoint utama. Menerima pertanyaan bebas dari user (bisa berupa
    pertanyaan informasi/kebijakan ATAU permintaan cek status tiket),
    lalu meneruskannya ke router untuk diproses dengan error handling.
    """
    if not request.query or not request.query.strip():
        return AskResponse(
            status="error",
            intent="unknown",
            data="Pertanyaan tidak boleh kosong. Silakan masukkan pertanyaan kebijakan atau ID tiket Anda.",
        )

    try:
        result = await handle_query(request.query.strip())
        return AskResponse(**result)
    except Exception as exc:
        logger.error(f"Gagal memproses request '/ask': {exc}", exc_info=True)
        return AskResponse(
            status="error",
            intent="error",
            data=(
                "Maaf, terjadi gangguan saat menghubungi layanan AI (LLM). "
                "Pastikan GEMINI_API_KEY valid dan koneksi internet aktif, lalu coba kembali."
            ),
        )