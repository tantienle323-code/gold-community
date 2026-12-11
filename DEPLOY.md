# Triển khai Gold Community lên máy chủ (chạy 24/7)

Mục tiêu: đưa sản phẩm lên Internet để **Bot Giá Vàng tự sống** (cảnh báo
biến động, bản tin sáng 8h, bình chọn hằng ngày) mà không phụ thuộc máy
cá nhân. Có hai phương án:

| | A. Render + Atlas (miễn phí) | B. VPS (~100k/tháng) |
|---|---|---|
| Chi phí | 0 đồng | Thuê VPS 1–2 GB RAM |
| Bot 24/7 | **Không thật**: service free ngủ sau ~15 phút vắng khách, bot nghỉ theo | Có, chạy liên tục |
| Dữ liệu/model vàng | Không có ổ đĩa bền: dashboard thiếu dữ liệu lịch sử + mô hình (giá trực tiếp vẫn chạy) | Có volume bền, đưa dữ liệu/model lên được |
| Độ khó | Bấm web, không cần dòng lệnh | Cần SSH + vài lệnh Docker |
| Hợp với | Dùng thử, demo, chia sẻ link | Chạy thật lâu dài |

> Dự báo của mô hình là thông tin tham khảo, không phải lời khuyên đầu tư.
> Giá Yahoo có thể trễ khoảng 10 phút so với sàn.

## Kiến trúc khi triển khai

```text
Trình duyệt người dùng
   │  https://<chat>                     ┌────────────────────┐
   ├────────────────────────────────────►│ chat (FastAPI)     │──► MongoDB
   │  iframe https://<gold>/?embed=true  │ bot tự động ở đây  │
   └────────────────────────────────────►│ gold (Streamlit)   │
                                         └─────────┬──────────┘
                              POST /api/bot/gold-signal (X-Bot-Secret)
                                                   └──► chat
```

Ba địa chỉ cần phân biệt (điền sai là iframe/link bot hỏng):

- `GOLD_DASHBOARD_URL` (phía chat): địa chỉ dashboard mà **trình duyệt**
  mở được. Backend cấp cho frontend qua `GET /api/config`; để trống khi
  chạy local, frontend tự suy `hostname:8501` như cũ.
- `CHAT_PUBLIC_URL` (phía gold): link "Về cộng đồng Chat" cho **trình duyệt**.
- `CHAT_API_URL` (phía gold): địa chỉ **server-to-server** để bot đẩy tín
  hiệu. Trên VPS/compose là `http://chat:8000` (mạng nội bộ); trên Render
  là URL public của service chat.

Secret phải khớp: `BOT_SECRET` (chat) = `GOLD_BOT_SECRET` (gold).
`AUTH_SECRET` (chat) tối thiểu 32 byte, đổi là mọi phiên đăng nhập hết hạn.
Tạo chuỗi ngẫu nhiên bằng:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

---

## Phương án A — Miễn phí: Render + MongoDB Atlas

### A1. Tạo MongoDB Atlas (free)

1. Đăng ký [mongodb.com/atlas](https://www.mongodb.com/atlas), tạo
   **Cluster M0 (Free)**, chọn region gần Việt Nam (Singapore).
2. **Database Access** → tạo user + mật khẩu (ghi lại; tránh ký tự đặc
   biệt trong mật khẩu để khỏi mã hóa URL).
3. **Network Access** → Add IP Address → **Allow Access From Anywhere**
   (`0.0.0.0/0`). Render free không có IP cố định nên bắt buộc bước này;
   bù lại mật khẩu user phải đủ mạnh.
4. **Connect → Drivers** → sao chép chuỗi kết nối dạng
   `mongodb+srv://<user>:<password>@<cluster>.mongodb.net/...`,
   thay `<password>` bằng mật khẩu thật. Đây là `MONGO_URI`.

### A2. Tạo Blueprint trên Render

1. Đăng ký [render.com](https://render.com) bằng tài khoản GitHub chứa
   repo này.
2. **New → Blueprint** → chọn repo `gold-community`. Render đọc
   `render.yaml` ở gốc repo và đề xuất 2 service:
   `gold-community-chat` và `gold-community-gold` (gói free, Singapore).
3. Điền các biến được hỏi (`sync: false`):
   - Service **chat**: `MONGO_URI` (chuỗi Atlas ở A1), `BOT_SECRET`
     (chuỗi ngẫu nhiên tự tạo), `CORS_ORIGINS` và `GOLD_DASHBOARD_URL`
     tạm để trống ở lần đầu (chưa biết URL), `ADMIN_USERNAME` /
     `ADMIN_PASSWORD` nếu muốn tài khoản quản trị (đặt cả hai hoặc trống
     cả hai), `YOUTUBE_API_KEY` tùy chọn.
     `AUTH_SECRET` Render tự sinh (`generateValue`).
   - Service **gold**: `GOLD_BOT_SECRET` = **giống hệt** `BOT_SECRET`
     vừa đặt; `CHAT_API_URL` và `CHAT_PUBLIC_URL` tạm để trống lần đầu.
4. **Apply** và chờ hai service build xong (lần đầu vài phút). Ghi lại
   hai URL dạng `https://gold-community-chat.onrender.com` và
   `https://gold-community-gold.onrender.com`.

### A3. Điền chéo địa chỉ rồi deploy lại

Vào **Environment** của từng service, bổ sung:

- Service **chat**:
  - `GOLD_DASHBOARD_URL` = URL service gold
  - `CORS_ORIGINS` = URL service chat
- Service **gold**:
  - `CHAT_API_URL` = URL service chat
  - `CHAT_PUBLIC_URL` = URL service chat

Lưu và **Manual Deploy → Deploy latest commit** cho cả hai. Thiếu bước
này thì nút Bảng giá vàng trong app Chat sẽ trỏ sai địa chỉ.

### A4. Hạn chế thật của gói free (đọc kỹ)

- Service free **ngủ sau ~15 phút** không có truy cập. Người mở đầu tiên
  chờ khoảng 30–60 giây. Trong lúc ngủ **bot không chạy**: cảnh báo
  ngưỡng giá bị lỡ; bản tin sáng 8h sẽ **đăng bù** ngay khi service thức
  dậy (cơ chế catchup có sẵn), nhưng nếu cả ngày không ai mở thì hôm đó
  không có bản tin đúng giờ.
- Giảm ngủ đông: dùng dịch vụ ping miễn phí (vd UptimeRobot,
  cron-job.org) gọi `https://gold-community-chat.onrender.com/api/health`
  mỗi **10 phút**. Cách này giữ service thức phần lớn thời gian, nhưng
  vẫn có thể bị Render giới hạn giờ chạy free theo tháng — coi là giải
  pháp tạm, không đảm bảo 24/7 thật.
- Ổ đĩa không bền: file người dùng tải lên (ảnh) mất khi service deploy
  lại/ngủ dậy; dashboard vàng **không có** `data/gold_data_processed.csv`
  và `models/gold_model.pkl` (hai thứ này không nằm trong repo) nên các
  tab cần dữ liệu lịch sử/mô hình sẽ báo thiếu dữ liệu — giá trực tiếp
  GC=F/SJC, ticker, phòng chat và bot vẫn hoạt động bình thường.
- Atlas M0 giới hạn 512 MB, đủ cho cộng đồng nhỏ.

Muốn hết các hạn chế trên → phương án B.

---

## Phương án B — VPS (~100k/tháng): Docker Compose

Yêu cầu: VPS Linux (Ubuntu 22.04/24.04, 1–2 GB RAM, 20 GB đĩa) có IP
public. Toàn bộ sản phẩm chạy bằng `docker-compose.yml` ở gốc repo:
MongoDB nội bộ (không mở ra Internet) + chat cổng 8000 + gold cổng 8501,
dữ liệu nằm trong volume bền.

### B1. Cài Docker và lấy code

```bash
# Cài Docker (Ubuntu)
curl -fsSL https://get.docker.com | sh

git clone https://github.com/tantienle323-code/gold-community.git
cd gold-community
```

### B2. Tạo file .env

```bash
cp .env.example .env
nano .env
```

Bắt buộc sửa: `AUTH_SECRET`, `BOT_SECRET` (chuỗi ngẫu nhiên, xem đầu
trang). Nên đặt thêm `ADMIN_USERNAME`/`ADMIN_PASSWORD`. Nếu đã có tên
miền (xem B4) thì điền `CORS_ORIGINS`, `GOLD_DASHBOARD_URL`,
`CHAT_PUBLIC_URL` theo tên miền; chưa có tên miền cứ để mặc định và mở
bằng `http://<IP>:8000` (frontend tự suy dashboard ở `<IP>:8501`).

### B3. Chạy

```bash
docker compose up -d --build
docker compose ps          # 3 container: mongo, chat, gold
docker compose logs -f chat
```

Mở `http://<IP-máy-chủ>:8000`, đăng ký tài khoản, vào phòng
**Tín hiệu giá vàng**. Nhớ mở tường lửa cổng 8000 và 8501 nếu nhà cung
cấp VPS có firewall riêng (chưa có HTTPS thì chỉ nên dùng thử nội bộ).

### B4. HTTPS bằng Caddy (khuyến nghị khi chạy thật)

Trỏ DNS hai bản ghi A về IP VPS: `chat.tenmiencuaban.vn` và
`vang.tenmiencuaban.vn`. Cài [Caddy](https://caddyserver.com) rồi tạo
`/etc/caddy/Caddyfile`:

```text
chat.tenmiencuaban.vn {
    reverse_proxy 127.0.0.1:8000
}

vang.tenmiencuaban.vn {
    reverse_proxy 127.0.0.1:8501
}
```

Caddy tự xin chứng chỉ HTTPS. Sau đó sửa `.env`:

```ini
CORS_ORIGINS=https://chat.tenmiencuaban.vn
GOLD_DASHBOARD_URL=https://vang.tenmiencuaban.vn
CHAT_PUBLIC_URL=https://chat.tenmiencuaban.vn
```

rồi `docker compose up -d` để áp dụng. Khi đã có HTTPS, đóng cổng
8000/8501 với bên ngoài (chỉ để Caddy gọi nội bộ) nếu muốn chặt chẽ hơn.

### B5. Đưa dữ liệu lịch sử + mô hình lên dashboard

Repo không chứa `gold/data/*.csv` và `gold/models/gold_model.pkl`.
Chép từ máy cá nhân vào volume của container gold:

```bash
# Trên máy cá nhân (thay <IP> và đường dẫn thật)
scp data/gold_data_processed.csv data/sjc_prices.csv root@<IP>:/tmp/
scp models/gold_model.pkl root@<IP>:/tmp/

# Trên VPS
docker compose cp /tmp/gold_data_processed.csv gold:/app/data/
docker compose cp /tmp/sjc_prices.csv gold:/app/data/
docker compose cp /tmp/gold_model.pkl gold:/app/models/
docker compose restart gold
```

Không chép cũng không sao: dashboard vẫn hiện giá trực tiếp, chỉ thiếu
phần phân tích lịch sử/dự báo mô hình.

### B6. Cập nhật và sao lưu

```bash
# Cập nhật code mới
git pull
docker compose up -d --build

# Sao lưu MongoDB ra file (chạy định kỳ, chép file về nơi khác)
docker compose exec mongo mongodump --archive=/tmp/backup.archive
docker compose cp mongo:/tmp/backup.archive ./backup-$(date +%F).archive

# Khôi phục khi cần
docker compose cp ./backup-YYYY-MM-DD.archive mongo:/tmp/backup.archive
docker compose exec mongo mongorestore --archive=/tmp/backup.archive --drop
```

Volume cần sao lưu: `mongo-data` (tài khoản, tin nhắn, điểm dự đoán),
`chat-uploads` (ảnh người dùng tải lên), `gold-data`, `gold-models`.
`docker compose down` **không** xóa volume; chỉ
`docker compose down -v` mới xóa — đừng chạy lệnh đó trên máy thật.

---

## Checklist kiểm chứng sau deploy

- [ ] Mở URL chat, đăng ký + đăng nhập được, giao diện navy/vàng hiện đúng.
- [ ] Thanh trên cùng hiện ticker giá vàng (không phải "chưa có dữ liệu").
- [ ] Bấm nút **Bảng giá vàng** ở cột trái: dashboard nhúng tải được
      trong app (không trắng trang, không lỗi iframe).
- [ ] Trong dashboard, sidebar có link **💬 Về cộng đồng Chat** trỏ đúng
      địa chỉ chat public.
- [ ] Vào phòng **Tín hiệu giá vàng**: có tin của Bot Giá Vàng. Nếu
      deploy sau 8h sáng, bản tin sáng + bình chọn hôm nay được đăng bù
      trong vòng vài phút sau khi backend khởi động.
- [ ] Bỏ phiếu bình chọn "Phiên tới giá vàng tăng hay giảm?" được;
      nút cúp mở được bảng xếp hạng.
- [ ] (Tùy chọn) Trong dashboard bật "Đẩy tín hiệu sang app Chat" rồi
      bấm nút đẩy dự báo ở Tab 1: tin bot xuất hiện trong phòng —
      chứng tỏ `BOT_SECRET`/`GOLD_BOT_SECRET` và `CHAT_API_URL` khớp.
- [ ] Tắt/mở lại service (hoặc `docker compose restart chat`): dữ liệu
      còn nguyên, bot không đăng trùng bản tin/cảnh báo.

## Sự cố thường gặp

- **Iframe dashboard trắng / trỏ về :8501 trên Render**: chưa điền
  `GOLD_DASHBOARD_URL` (bước A3) hoặc chưa deploy lại sau khi điền.
  Kiểm tra nhanh: mở `https://<chat>/api/config` phải trả đúng URL gold.
- **Bot không đẩy được tín hiệu từ dashboard**: `BOT_SECRET` và
  `GOLD_BOT_SECRET` lệch nhau, hoặc `CHAT_API_URL` sai. Xem log service
  gold; phía chat trả 401 khi secret sai.
- **Chat không khởi động, log báo Mongo**: `MONGO_URI` sai, hoặc Atlas
  chưa mở Network Access `0.0.0.0/0`, hoặc mật khẩu chứa ký tự đặc biệt
  chưa mã hóa URL.
- **Lần mở đầu rất chậm (Render free)**: service đang thức dậy sau khi
  ngủ — bình thường ở gói free, xem mục A4.
