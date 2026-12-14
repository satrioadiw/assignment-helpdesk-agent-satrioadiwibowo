"""
Modul RAG — mengubah knowledge base menjadi embedding, menyimpannya ke FAISS,
melakukan semantic search, lalu menghasilkan jawaban menggunakan LLM.
"""

import asyncio
import os
import faiss
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from google import genai

load_dotenv()

KNOWLEDGE_BASE_PATH = "data/it_helpdesk_knowledge_base.csv"
EMBEDDING_MODELS = ["text-embedding-004", "gemini-embedding-001"]
GENERATION_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

_client = None
_index = None
_documents = None
_df = None
_active_embedding_model = None


def _get_client() -> genai.Client:
    """Inisialisasi Gemini Client secara lazy setelah environment variable dimuat."""
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY tidak ditemukan. Pastikan sudah diisi di file .env."
            )
        _client = genai.Client(api_key=api_key)
    return _client


def _get_embedding(text: str) -> list[float]:
    """Menghasilkan vektor embedding dari teks menggunakan Gemini Embedding API."""
    global _active_embedding_model
    client = _get_client()

    models_to_try = (
        [_active_embedding_model]
        if _active_embedding_model
        else EMBEDDING_MODELS
    )

    last_error = None
    for model_name in models_to_try:
        try:
            result = client.models.embed_content(
                model=model_name,
                contents=text,
            )
            _active_embedding_model = model_name
            return result.embeddings[0].values
        except Exception as exc:
            last_error = exc

    raise RuntimeError(f"Gagal membuat embedding dari Gemini API: {last_error}")


def build_index():
    """
    Memuat knowledge base CSV, membuat embedding untuk setiap baris FAQ,
    dan menyimpannya ke dalam index FAISS (disimpan di cache memori).
    """
    global _index, _documents, _df

    if _index is not None and _documents is not None:
        return _index

    if not os.path.exists(KNOWLEDGE_BASE_PATH):
        raise FileNotFoundError(
            f"File knowledge base tidak ditemukan di: {KNOWLEDGE_BASE_PATH}"
        )

    _df = pd.read_csv(KNOWLEDGE_BASE_PATH)

    documents = []
    embeddings_list = []

    for _, row in _df.iterrows():
        doc_text = (
            f"Kategori: {row['category']} | "
            f"Pertanyaan: {row['question']} | "
            f"Jawaban: {row['answer']}"
        )
        emb = _get_embedding(doc_text)
        embeddings_list.append(emb)
        documents.append(
            {
                "faq_id": int(row["faq_id"]),
                "category": str(row["category"]),
                "question": str(row["question"]),
                "answer": str(row["answer"]),
                "text": doc_text,
            }
        )

    embeddings_matrix = np.array(embeddings_list, dtype="float32")
    faiss.normalize_L2(embeddings_matrix)

    dimension = embeddings_matrix.shape[1]
    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings_matrix)

    _index = index
    _documents = documents
    return _index


def semantic_search(query: str, top_k: int = 3) -> list[dict]:
    """
    Mencari top_k dokumen paling relevan dari index FAISS berdasarkan query user.
    """
    if _index is None or _documents is None:
        build_index()

    query_emb = np.array([_get_embedding(query)], dtype="float32")
    faiss.normalize_L2(query_emb)

    k = min(top_k, len(_documents))
    scores, indices = _index.search(query_emb, k)

    results = []
    for score, idx in zip(scores[0], indices[0]):
        if idx != -1:
            doc = dict(_documents[idx])
            doc["score"] = float(score)
            results.append(doc)

    return results


async def answer_from_knowledge_base(query: str) -> str:
    """
    Menjalankan alur lengkap RAG:
      1. Semantic search pada index FAISS
      2. Menyusun prompt terstruktur (Persona / Task / Context / Format)
      3. Memanggil Gemini LLM untuk menghasilkan jawaban akurat
    """
    retrieved_docs = await asyncio.to_thread(semantic_search, query, 3)

    if not retrieved_docs:
        return (
            "Maaf, tidak ditemukan informasi yang relevan dalam knowledge base perusahaan. "
            "Silakan hubungi tim HR atau IT Support secara langsung."
        )

    context_blocks = []
    for i, doc in enumerate(retrieved_docs, start=1):
        context_blocks.append(
            f"[Dokumen {i} - Kategori: {doc['category']}]\n"
            f"Pertanyaan: {doc['question']}\n"
            f"Jawaban: {doc['answer']}"
        )
    context_text = "\n\n".join(context_blocks)

    prompt = f"""### PERSONA
Kamu adalah AI IT & HR Helpdesk Assistant internal perusahaan yang ramah, profesional, akurat, dan membantu karyawan.

### TASK
Jawab pertanyaan karyawan HANYA berdasarkan fakta dan kebijakan yang tertulis pada bagian CONTEXT di bawah ini.
- Jangan mengarang, berasumsi, atau menambahkan informasi di luar CONTEXT.
- Jika informasi di dalam CONTEXT tidak cukup atau tidak relevan untuk menjawab pertanyaan karyawan, katakan dengan sopan bahwa informasi tersebut belum tersedia di knowledge base perusahaan dan sarankan karyawan untuk menghubungi tim HR atau IT Support secara langsung.

### CONTEXT
{context_text}

### FORMAT
Berikan jawaban dalam bahasa Indonesia yang jelas, ringkas, sopan, dan mudah dipahami karyawan (gunakan poin-poin jika terdapat beberapa langkah atau ketentuan).

Pertanyaan Karyawan: {query}
Jawaban:"""

    client = _get_client()
    response = await asyncio.to_thread(
        client.models.generate_content,
        model=GENERATION_MODEL,
        contents=prompt,
    )

    if not response or not response.text:
        raise RuntimeError("LLM mengembalikan respons kosong.")

    return response.text.strip()