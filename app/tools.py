"""
Modul Tools — fungsi-fungsi "aksi" yang dipanggil router ketika intent
BUKAN pertanyaan informasi/kebijakan, melainkan permintaan spesifik
yang butuh pengecekan data langsung (bukan retrieval semantik).
"""

import os
import pandas as pd

MOCK_TICKETS_PATH = "data/mock_tickets.csv"


def get_ticket_status(ticket_id: str) -> str:
    """
    Mencari status tiket berdasarkan ticket_id pada data mock_tickets.csv.
    Mengembalikan pesan informatif baik saat tiket ditemukan maupun tidak ditemukan.
    """
    if not ticket_id or not ticket_id.strip():
        return (
            "ID tiket tidak ditemukan dalam pertanyaan Anda. "
            "Silakan sertakan nomor tiket dengan format TICKET-XXXX (contoh: TICKET-0001)."
        )

    normalized_id = ticket_id.strip().upper()

    if not os.path.exists(MOCK_TICKETS_PATH):
        return (
            "Maaf, database tiket saat ini tidak dapat diakses. "
            "Silakan hubungi tim IT Support."
        )

    try:
        df = pd.read_csv(MOCK_TICKETS_PATH)
    except Exception:
        return (
            "Maaf, terjadi kendala saat membaca data tiket. "
            "Silakan coba beberapa saat lagi."
        )

    matched = df[df["ticket_id"].astype(str).str.strip().str.upper() == normalized_id]

    if matched.empty:
        return (
            f"Tiket dengan ID '{normalized_id}' tidak ditemukan dalam sistem kami. "
            "Mohon periksa kembali nomor tiket Anda atau hubungi tim IT Support."
        )

    row = matched.iloc[0]
    return (
        f"Berikut informasi status tiket Anda:\n"
        f"- ID Tiket: {row['ticket_id']}\n"
        f"- Nama Karyawan: {row['employee_name']}\n"
        f"- Kategori: {row['category']}\n"
        f"- Subjek: {row['subject']}\n"
        f"- Status Saat Ini: {row['status']}\n"
        f"- Pembaruan Terakhir: {row['last_update']}"
    )