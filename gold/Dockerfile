# Dashboard phân tích & dự báo giá vàng (Streamlit)
# Nền tảng đám mây (Render/Railway/...) cấp cổng qua biến PORT;
# chạy local/docker compose mặc định 8501 như cũ.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Thư mục dữ liệu/model không nằm trong repo (xem DEPLOY.md):
# tạo sẵn để gắn volume hoặc để app chạy chế độ chỉ giá trực tiếp.
RUN mkdir -p data models

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/_stcore/health' % os.getenv('PORT','8501'), timeout=4)"

CMD ["sh", "-c", "python -m streamlit run app.py --server.address 0.0.0.0 --server.port ${PORT:-8501} --server.headless true"]
