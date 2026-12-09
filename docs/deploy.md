# Đưa app lên mạng miễn phí (demo bằng Cloudflare quick tunnel)

App vẫn chạy trên máy của bạn bằng Docker như bình thường. Cloudflare Tunnel chỉ là "đường ống" tạo ra một link `https://….trycloudflare.com` để người khác mở app từ bất kỳ đâu. **0 đồng**, không cần tài khoản, không cần tên miền.

```
Người xem ──https──▶ abc-xyz.trycloudflare.com ──tunnel──▶ máy bạn
                                                          frontend :3000 ──/api/*──▶ backend :8000 ──▶ Postgres
```

Chỉ cổng 3000 (frontend) được đưa ra ngoài. Backend và database không lộ trực tiếp.

**Giới hạn cần biết**

- Máy bạn phải bật và Docker phải chạy thì link mới vào được.
- Link **đổi mỗi lần** bật tunnel, nên chỉ hợp để demo (cho thầy, bạn bè, nhà tuyển dụng), không hợp để chạy lâu dài.
- Quick tunnel là dịch vụ thử nghiệm của Cloudflare, không cam kết uptime.

---

## Bước 1 — Đặt mã truy cập (bắt buộc)

App không có đăng nhập. Nếu không đặt mã, ai có link cũng xem được tài liệu của bạn và dùng quota Gemini của bạn.

Mở file `.env` ở thư mục gốc repo, thêm (hoặc sửa) dòng:

```
ACCESS_KEY=dat-mot-ma-kho-doan-o-day
```

Mã nên dài, khó đoán (ví dụ 4–5 từ ngẫu nhiên nối bằng dấu gạch). Người xem lần đầu mở app sẽ được hỏi mã này; trình duyệt nhớ mã cho lần sau.

> Trước khi demo, nên xóa tài liệu có thông tin cá nhân (tên, mã số sinh viên…) khỏi trang **Tài liệu** và chỉ để tài liệu mẫu.

## Bước 2 — Chạy app kèm tunnel

Trong thư mục repo (nhánh `main` — bản ổn định):

```bash
git checkout main
git pull
docker compose --profile tunnel up -d --build
```

`--profile tunnel` bật thêm container `tunnel`. Không có cờ này thì app chỉ chạy local như trước.

## Bước 3 — Lấy link

```bash
docker compose logs tunnel
```

Tìm dòng có `https://….trycloudflare.com` (thường nằm trong một khung chữ). Trên Windows PowerShell có thể lọc nhanh:

```powershell
docker compose logs tunnel | Select-String trycloudflare
```

Nếu chưa thấy, đợi 5–10 giây rồi chạy lại lệnh.

## Bước 4 — Kiểm tra

1. Mở link bằng **điện thoại dùng 4G** (không dùng wifi nhà) để chắc chắn người ngoài vào được.
2. App hỏi **mã truy cập** → nhập mã ở Bước 1.
3. Upload thử một file nhỏ, hỏi một câu tiếng Việt và một câu tiếng Anh, bấm vào trích dẫn `[1]`.

## Bước 5 — Tắt khi demo xong

```bash
docker compose stop tunnel
```

Link cũ ngừng hoạt động ngay. App local vẫn chạy ở http://localhost:3000. Lần sau bật lại (`docker compose --profile tunnel up -d`) sẽ có link **mới**.

---

## Cập nhật code có làm bản demo bị hỏng không?

Không, nếu theo quy trình nhánh:

- Code mới vào `d_dev` trước; bản demo chạy từ `main`.
- Khi bạn merge `d_dev` vào `main` và muốn demo bản mới: `git pull` rồi `docker compose --profile tunnel up -d --build`. Nếu build lỗi, container cũ vẫn chạy.
- Dữ liệu (database, file upload) nằm trong thư mục `data/` trên máy, không mất khi build lại.

## Sau này muốn link cố định?

Mua một tên miền rẻ, đưa lên Cloudflare (miễn phí) và tạo **named tunnel** thay cho quick tunnel: link cố định, có thể thêm Cloudflare Access (đăng nhập bằng email). Phần code không cần đổi.

## Gặp lỗi

| Hiện tượng | Cách xử lý |
|---|---|
| Không thấy link trong log | Đợi thêm vài giây; kiểm tra máy có Internet; `docker compose restart tunnel` |
| Mở link báo lỗi 502/1033 | Frontend chưa chạy xong: `docker compose ps`, đợi `frontend` lên rồi tải lại |
| Nhập mã xong vẫn hỏi lại | Mã sai, hoặc vừa đổi `ACCESS_KEY` mà chưa `docker compose up -d backend` |
| Upload file lớn rất chậm | Bình thường với PDF nhiều trang (OCR + giới hạn quota Gemini free); trang Tài liệu hiện tiến độ |
