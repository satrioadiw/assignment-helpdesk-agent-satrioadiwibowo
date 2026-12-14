FROM python:3.11-slim

WORKDIR /app

# Copy requirements.txt terlebih dahulu, lalu install dependencies
# (praktik yang baik agar Docker layer caching bekerja optimal)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy seluruh source code dan folder data ke dalam container
COPY . .

# Tentukan port yang akan digunakan (8000) dan expose port tersebut
EXPOSE 8000

# Jalankan aplikasi FastAPI menggunakan uvicorn pada 0.0.0.0 agar dapat diakses dari luar container
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]