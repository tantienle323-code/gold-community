# KaratChat — Cộng đồng nhà đầu tư vàng

Một sản phẩm duy nhất hợp nhất hai ứng dụng:

- **KaratChat — app Chat** (`chat/`) — cộng đồng thảo luận: chat riêng/nhóm, phòng
  **Tín hiệu giá vàng**, bình chọn, @mention, chuyển tiếp tin, gọi video,
  thanh giá vàng trực tiếp và bảng giá vàng nhúng ngay trong app.
- **Phân tích & dự báo giá vàng AI** (`gold/`) — dashboard Streamlit: giá
  GC=F/SJC trực tiếp, mô hình học máy dự báo hướng phiên tới, backtest,
  cảnh báo ngưỡng giá, vị thế giá và premium SJC.

Người dùng chỉ mở **một địa chỉ, đăng nhập một lần**: KaratChat là nhà chính,
dashboard giá vàng nằm bên trong, và **Bot Giá Vàng** tự đăng giá/dự báo/cảnh
báo vào phòng Tín hiệu giá vàng để cả cộng đồng cùng thảo luận.

> Dự báo của mô hình là thông tin tham khảo, không phải lời khuyên đầu tư.
> Giá Yahoo có thể trễ khoảng 10 phút so với sàn.

## Kiến trúc

```text
Người dùng
   │
   ▼
chat/  FastAPI + WebSocket + MongoDB   http://127.0.0.1:8000
   │        ▲
   │        │ POST /api/bot/gold-signal  (header X-Bot-Secret)
   │        │
   └── nhúng iframe ──► gold/  Streamlit   http://127.0.0.1:8501
                        giá trực tiếp · mô hình AI · cảnh báo
```

Hợp đồng tích hợp: app vàng đẩy tín hiệu qua
`POST /api/bot/gold-signal` với header `X-Bot-Secret` khớp `BOT_SECRET`
phía chat (`GOLD_BOT_SECRET` phía vàng), phòng `gold-signals`, tài khoản
bot `goldbot` ("Bot Giá Vàng").

## Chạy thử

Yêu cầu: Python 3.11+, MongoDB đang chạy.

```bash
# 1) App Chat (cổng 8000)
cd chat/backend
pip install -r requirements.txt
# tạo .env.local từ .env.local.example, đặt BOT_SECRET
python -m uvicorn main:app --host 127.0.0.1 --port 8000

# 2) App Giá vàng (cổng 8501)
cd gold
pip install -r requirements.txt
# đặt biến môi trường GOLD_BOT_SECRET trùng BOT_SECRET phía chat
# (và CHAT_API_URL nếu chat không chạy ở http://127.0.0.1:8000)
python -m streamlit run app.py --server.port 8501
```

Mở `http://127.0.0.1:8000`, đăng ký/đăng nhập, vào phòng
**Tín hiệu giá vàng** hoặc bấm nút **Bảng giá vàng** ở cột trái.
Trong dashboard vàng, bật công tắc "Đẩy tín hiệu sang KaratChat" ở sidebar
để cảnh báo ngưỡng giá và dự báo tự đăng vào phòng chat.

## Triển khai lên máy chủ (24/7)

Đưa sản phẩm lên Internet để Bot Giá Vàng tự sống không phụ thuộc máy cá
nhân: xem **[DEPLOY.md](DEPLOY.md)** — phương án A miễn phí
(Render + MongoDB Atlas, có hạn chế ngủ đông của gói free) và phương án B
VPS bằng Docker Compose (`docker-compose.yml` + `.env.example` ở gốc repo,
`render.yaml` cho Render Blueprint).

## Cấu trúc thư mục

```text
chat/
  backend/     FastAPI: main.py, database.py, tests/
  chat-app/    Giao diện web (HTML/CSS/JS, navy-vàng kính mờ)
  Dockerfile, docker-compose.yml
gold/
  app.py       Dashboard Streamlit 5 tab
  src/         live_price, sjc_live, chat_push, price_alerts, train, ...
  tests/       Kiểm thử
  .streamlit/  Theme navy/vàng
  Dockerfile
docker-compose.yml, .env.example, render.yaml, DEPLOY.md
               Gói triển khai máy chủ (xem DEPLOY.md)
```

## Nguồn gốc

Sản phẩm được hợp nhất từ hai đồ án tại Học viện Hàng không Việt Nam:
Chat Realtime (Nhóm 01 — Lập trình mạng) và Hệ thống phân tích & dự báo
giá vàng AI (Nhóm 2 — Đồ án chuyên ngành). Hai repo đồ án gốc vẫn được
giữ riêng làm hồ sơ môn học; repo này là bản sản phẩm chung.
