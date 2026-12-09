# spec.md — Bilingual Doc Q&A RAG (v1.1)

> **Trạng thái:** v1.0, có hiệu lực khi PR đầu tiên được merge. Gặp điểm chưa có trong spec: hỏi lại, không tự đoán.
> **Nguyên tắc:** File này là nguồn sự thật duy nhất. Mọi code, PR, test phải theo đúng spec. Muốn làm khác spec thì sửa spec trước (qua PR riêng), rồi mới sửa code.

---

## 1. Mục tiêu

Một web app nhỏ cho phép **một người dùng** upload tài liệu của mình và **hỏi đáp bằng tiếng Việt hoặc tiếng Anh** dựa trên nội dung tài liệu, câu trả lời **stream** từng phần và có **trích dẫn** đoạn nguồn. Các cuộc hội thoại được lưu lại để mở lại sau.

Mục đích dự án: **học tập + portfolio**. Vì vậy ưu tiên: code sạch, ít thành phần, dễ chạy (một lệnh `docker compose up`), dễ demo, README tốt.

### 1.1 Ngoài phạm vi (non-goals)

- Đăng nhập, nhiều người dùng, phân quyền.
- Nguồn dữ liệu khác ngoài upload file (không crawl web, không Google Drive, không API ngoài).
- Hàng đợi/worker riêng (Celery, Redis, arq…), object storage riêng (MinIO, S3), microservice tách rời. Redis + worker là bước nâng cấp đầu tiên nếu OCR file lớn làm backend chậm; MinIO khi deploy nhiều bản backend.
- Rerank bằng model riêng, agent, tool calling.
- Triển khai production, scale, giám sát.
- OCR cho ảnh nằm trong DOCX/XLSX, và upload file ảnh rời (PNG, JPG). OCR chỉ áp dụng cho PDF.
- Giao diện tiếng Anh (UI chỉ tiếng Việt).

## 2. Quyết định đã chốt

| Mục | Quyết định |
|---|---|
| Người dùng | 1 người, không đăng nhập |
| Nguồn tri thức | Chỉ upload file: PDF, TXT, MD, DOCX, XLSX |
| Ngôn ngữ | Tài liệu & câu hỏi: Việt + Anh. UI: tiếng Việt |
| LLM + embedding | Gemini API (khóa `GEMINI_API_KEY`) |
| Frontend | Next.js + TypeScript + shadcn/ui (Tailwind CSS) — xem 6.1 |
| Backend | FastAPI (Python) — một service duy nhất |
| Database | PostgreSQL + pgvector |
| Chạy | Docker Compose (db + backend + frontend) |
| Mã nguồn | Repo GitHub `bilingual-doc-qa-rag` (Q-01), làm việc qua branch + PR |

## 3. User stories

- **US-1** Là người dùng, tôi upload một hoặc nhiều file để hệ thống "đọc" được tài liệu của tôi.
- **US-2** Tôi xem danh sách tài liệu, trạng thái xử lý (đang xử lý / sẵn sàng / lỗi) và xóa tài liệu không cần nữa.
- **US-3** Tôi đặt câu hỏi và thấy câu trả lời hiện dần (streaming).
- **US-4** Tôi thấy câu trả lời dựa vào đoạn nào của tài liệu nào (trích dẫn) và mở được đoạn gốc.
- **US-5** Tôi xem lại, mở tiếp, đổi tên và xóa các cuộc hội thoại cũ.
- **US-6** Khi tài liệu không có thông tin, hệ thống nói rõ là không tìm thấy thay vì bịa.

## 4. Yêu cầu chức năng

### 4.1 Tài liệu (DOC)

- **FR-DOC-1** Upload file qua giao diện (kéo thả hoặc chọn file), nhiều file một lần.
- **FR-DOC-2** Chỉ nhận đuôi `.pdf .txt .md .docx .xlsx`. File khác bị từ chối với thông báo tiếng Việt.
- **FR-DOC-3** Dung lượng tối đa mỗi file: **20 MB** (env `MAX_UPLOAD_MB`). Quá giới hạn → từ chối.
- **FR-DOC-4** Sau khi upload, tài liệu có trạng thái `processing` → `ready` hoặc `failed` (kèm lý do lỗi). Xử lý chạy nền trong chính backend (FastAPI `BackgroundTasks`), không cần worker riêng. Khi backend khởi động lại, các tài liệu còn `processing` (bị ngắt giữa chừng) được xử lý lại tự động.
- **FR-DOC-5** Danh sách tài liệu hiển thị: tên file, loại, dung lượng, số chunk, trạng thái, ngày upload. Trang tự cập nhật trạng thái (polling mỗi 2 giây khi còn tài liệu `processing`).
- **FR-DOC-6** Xóa tài liệu: xóa bản ghi, file gốc trên đĩa và mọi chunk/embedding liên quan. Có hộp thoại xác nhận.
- **FR-DOC-7** Upload trùng file (cùng hash SHA-256) → từ chối, báo "Tài liệu đã tồn tại".
- **FR-DOC-8** PDF có trang scan hoặc có ảnh chứa chữ → OCR các trang đó (xem 9.1.1). File vẫn không có chữ nào sau OCR → `failed` với lý do "Không trích xuất được văn bản".
- **FR-DOC-9** Trong lúc xử lý PDF có OCR, danh sách tài liệu hiển thị tiến độ "Đang OCR trang x/y".

### 4.2 Hỏi đáp (CHAT)

- **FR-CHAT-1** Gửi câu hỏi trong một cuộc hội thoại; nếu chưa có hội thoại thì tạo mới.
- **FR-CHAT-2** Câu trả lời stream về trình duyệt qua SSE, hiện dần từng phần.
- **FR-CHAT-3** Phạm vi tìm kiếm: **toàn bộ tài liệu `ready`** (không chọn tài liệu theo hội thoại).
- **FR-CHAT-4** Ngữ cảnh hội thoại: gửi kèm tối đa **6 tin nhắn gần nhất** cho LLM để hiểu câu hỏi nối tiếp.
- **FR-CHAT-5** Ngôn ngữ trả lời: **theo ngôn ngữ của câu hỏi** (hỏi tiếng Việt → trả lời tiếng Việt, hỏi tiếng Anh → tiếng Anh), bất kể ngôn ngữ tài liệu.
- **FR-CHAT-6** Không có tài liệu `ready` nào → không gọi LLM, trả thông báo "Bạn chưa có tài liệu nào sẵn sàng".
- **FR-CHAT-7** Không có chunk nào vượt ngưỡng `MIN_SCORE` → không gọi LLM, trả câu cố định "Mình không tìm thấy thông tin này trong tài liệu của bạn." (không dùng kiến thức chung). Nếu có chunk nhưng chúng không chứa câu trả lời, LLM cũng phải nói không tìm thấy.
- **FR-CHAT-8** Người dùng bấm "Dừng" để ngắt stream; phần đã nhận được lưu lại.

### 4.3 Trích dẫn (CITE)

- **FR-CITE-1** LLM đánh dấu nguồn bằng `[1]`, `[2]`… tương ứng thứ tự chunk được đưa vào prompt.
- **FR-CITE-2** Mỗi câu trả lời lưu kèm danh sách nguồn: số thứ tự, tài liệu, vị trí (trang PDF / sheet XLSX / không có với TXT-MD-DOCX), đoạn trích, điểm tương đồng.
- **FR-CITE-3** UI hiển thị `[n]` có thể bấm; bấm vào hiện popover gồm tên file + vị trí + nội dung đoạn gốc. Dưới câu trả lời có danh sách nguồn thu gọn.
- **FR-CITE-4** Chỉ hiển thị nguồn thực sự được nhắc trong câu trả lời; số `[n]` không tồn tại thì bỏ qua.
- **FR-CITE-5** Nguồn trỏ tới tài liệu đã bị xóa vẫn hiện đoạn trích đã lưu, kèm nhãn "Tài liệu đã bị xóa".

### 4.4 Lịch sử hội thoại (CONV)

- **FR-CONV-1** Thanh bên liệt kê hội thoại, mới nhất trên cùng.
- **FR-CONV-2** Tiêu đề tự đặt = 60 ký tự đầu của câu hỏi đầu tiên (không gọi LLM để đặt tên).
- **FR-CONV-3** Đổi tên, xóa hội thoại (có xác nhận).
- **FR-CONV-4** Mở hội thoại cũ hiện đầy đủ tin nhắn và trích dẫn, có thể hỏi tiếp.

## 5. Yêu cầu phi chức năng

- **NFR-1** Chạy toàn bộ bằng `docker compose up` sau khi tạo file `.env` với `GEMINI_API_KEY`.
- **NFR-2** Khóa API chỉ nằm ở backend, không bao giờ gửi về frontend, không commit vào git (`.env` trong `.gitignore`; repo bật Secret scanning + Push protection).
- **NFR-3** Token đầu tiên của câu trả lời xuất hiện trong ≤ 3 giây (điều kiện mạng bình thường).
- **NFR-4** Toàn bộ chuỗi trên UI là tiếng Việt, gom ở một file (`frontend/src/lib/strings.ts`).
- **NFR-5** Ít phụ thuộc: chỉ thêm thư viện khi spec cần. (Ngoại lệ đã duyệt: shadcn/ui và các gói nó cần, xem 6.1.)
- **NFR-6** Test: `pytest` cho backend, Gemini được giả lập (mock) nên test không cần API key. Bắt buộc test: parsing (mỗi loại file), chunking, citation parsing, các API chính. Frontend: `eslint` + `tsc` + `next build`.
- **NFR-7** CI: GitHub Actions chạy trên mỗi PR: `ruff check` + `pytest` (backend, có service Postgres+pgvector), `npm run lint` + `npm run build` (frontend). PR chỉ merge khi CI xanh.

## 6. Kiến trúc

```
Trình duyệt ──HTTP/SSE──▶ Next.js (frontend, :3000)
                              │  /api/* được Next.js chuyển tiếp (rewrites)
                              ▼
                         FastAPI (backend, :8000) ──▶ Gemini API (chat + embedding)
                              │
                              ▼
                    PostgreSQL + pgvector (:5432)
                    File gốc: volume ./data/uploads
```

- 3 container: `db`, `backend`, `frontend`; thêm `tunnel` (cloudflared, profile `tunnel`) khi cần link demo công khai — xem `docs/deploy.md`.
- Mọi thao tác lưu/đọc/xóa file gốc chỉ nằm trong `services/storage.py` (3 hàm `save`, `open`, `delete`), để sau này đổi sang MinIO chỉ sửa một file.
- Backend chia lớp đơn giản: `api/` (route) → `services/` (logic) → `db/` (truy vấn). Không thêm lớp trừu tượng khác.
- Truy cập DB: SQLAlchemy 2.x + Alembic migration. Driver `psycopg` 3.
- Trình duyệt chỉ gọi Next.js; Next.js chuyển tiếp `/api/*` sang FastAPI (rewrites trong `next.config.ts`, địa chỉ backend lấy từ `BACKEND_URL` lúc build). Một origin duy nhất nên không cần CORS và chỉ cần đưa một cổng (3000) ra Internet.

### 6.1 Giao diện (UI)

Mục tiêu: giao diện gọn, có chủ đích, **không có "vẻ AI làm"** (Allen chốt 2026-12-09).

- **UI-1 Component:** dùng **shadcn/ui** (Tailwind CSS + Radix, icon `lucide-react`). Component được sinh vào `frontend/src/components/ui/` bằng CLI `shadcn` và chỉ thêm component nào thật sự dùng. Không tự viết lại thứ shadcn đã có (Button, Table, Dialog, AlertDialog, Popover, Badge, Input, Textarea, ScrollArea, Sonner…).
- **UI-2 Hộp thoại xác nhận** (FR-DOC-6, FR-CONV-3) dùng `AlertDialog` của shadcn, không dùng `window.confirm`. Thông báo lỗi/thành công dùng toast (`sonner`).
- **UI-3 Taste skill — bắt buộc cho AI:** mỗi khi AI viết hoặc sửa code giao diện (trang, component, CSS), AI phải nạp và làm theo **taste skill** của Allen (skill `taste-skill` từ [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill), gọi bằng `/taste-skill`) *trước khi* viết code. Nếu phiên làm việc không có skill này thì dừng lại hỏi Allen, không tự bỏ qua. Skill này viết cho website giới thiệu (hero, mỗi section một màn hình, ảnh chụp, gate); với app này chỉ áp dụng **các quy tắc chung** của nó: một hệ thống nút/bo góc/thẻ, không màu tím, hover và nhấn có phản hồi, chữ rõ ràng (nút = động từ + đối tượng), kiểm tra ở 390 và 320 px, vùng bấm ≥ 44 px trên điện thoại, focus và tương phản (Allen chốt 2026-12-09). Không làm landing page. Mỗi PR có thay đổi UI ghi rõ đã áp dụng taste skill và kèm ảnh chụp màn hình.
- **UI-4 Quy tắc chống "vẻ AI":** không gradient tím/xanh, không glassmorphism, không emoji làm icon, không đổ bóng và bo góc quá đà, không chữ gradient, không câu chữ marketing sáo rỗng. Bảng màu trung tính + **một** màu nhấn; khoảng cách theo thang của Tailwind; phân cấp bằng cỡ chữ, độ đậm và khoảng trắng thay vì khung viền chồng chất.
- **UI-5 Chữ:** một font sans hỗ trợ đầy đủ tiếng Việt có dấu, nạp qua `next/font` với subset `vietnamese`.
- **UI-6** Hỗ trợ sáng/tối theo cài đặt hệ thống (biến màu của shadcn), bố cục dùng được từ 360 px (điện thoại) trở lên, điều khiển được bằng bàn phím.

### 6.2 Mã truy cập (khi đưa app ra Internet)

App không có đăng nhập. Khi chạy công khai (ví dụ qua Cloudflare Tunnel), đặt `ACCESS_KEY` trong `.env`: mọi request `/api/*` (trừ `/api/health` và preflight `OPTIONS`) phải có header `X-Access-Key` đúng mã, sai thì `401 UNAUTHORIZED`. Frontend gặp 401 thì hiện hộp thoại nhập mã, lưu mã trong `localStorage` của trình duyệt. Để trống `ACCESS_KEY` = không kiểm tra (chạy local). Allen chốt 2026-12-09.

## 7. Mô hình dữ liệu

```sql
documents (
  id            UUID PK,
  filename      TEXT NOT NULL,
  file_type     TEXT NOT NULL,            -- pdf|txt|md|docx|xlsx
  size_bytes    INTEGER NOT NULL,
  sha256        TEXT NOT NULL UNIQUE,
  storage_path  TEXT NOT NULL,
  status        TEXT NOT NULL,            -- processing|ready|failed
  error         TEXT NULL,
  warning       TEXT NULL,                -- ví dụ: chỉ OCR 100 trang đầu
  progress      TEXT NULL,                -- ví dụ: "Đang OCR trang 3/12"
  chunk_count   INTEGER NOT NULL DEFAULT 0,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
)

chunks (
  id            UUID PK,
  document_id   UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  chunk_index   INTEGER NOT NULL,
  content       TEXT NOT NULL,
  page          INTEGER NULL,             -- PDF
  sheet         TEXT NULL,                -- XLSX
  ocr           BOOLEAN NOT NULL DEFAULT false,
  embedding     VECTOR(768) NOT NULL,
  content_tsv   TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED
)
-- index: HNSW (embedding vector_cosine_ops); GIN (content_tsv)

conversations (
  id            UUID PK,
  title         TEXT NOT NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
)

messages (
  id               UUID PK,
  conversation_id  UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  role             TEXT NOT NULL,         -- user|assistant
  content          TEXT NOT NULL,
  citations        JSONB NULL,            -- [{n, document_id, filename, page, sheet, ocr, snippet, score}]
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
)
```

Ghi chú: `citations` lưu bản sao `filename` + `snippet` để vẫn hiển thị được khi tài liệu bị xóa (FR-CITE-5). `GET /conversations/{id}` thêm trường `document_deleted` (true/false) vào mỗi trích dẫn, tính lúc đọc.

## 8. API contract (prefix `/api`)

| Method | Path | Mô tả | Thành công |
|---|---|---|---|
| GET | `/health` | Kiểm tra sống + kết nối DB | `200 {"status":"ok"}` |
| POST | `/documents` | Upload (multipart, field `files`, nhiều file) | `201 [Document]` |
| GET | `/documents` | Danh sách | `200 [Document]` |
| GET | `/documents/{id}` | Chi tiết | `200 Document` |
| DELETE | `/documents/{id}` | Xóa | `204` |
| GET | `/conversations` | Danh sách | `200 [Conversation]` |
| POST | `/conversations` | Tạo mới | `201 Conversation` |
| GET | `/conversations/{id}` | Chi tiết + messages | `200 ConversationDetail` |
| PATCH | `/conversations/{id}` | Đổi tên `{title}` | `200 Conversation` |
| DELETE | `/conversations/{id}` | Xóa | `204` |
| POST | `/conversations/{id}/messages` | Gửi câu hỏi `{content}`, trả **SSE** | `200 text/event-stream` |

**Sự kiện SSE** của `POST /conversations/{id}/messages`:

```
event: sources   data: {"sources":[{n, document_id, filename, page, sheet, ocr, snippet, score}]}
event: token     data: {"text":"..."}            (lặp nhiều lần)
event: done      data: {"message_id":"...", "citations":[...]}   (chỉ các nguồn được nhắc)
event: error     data: {"code":"...", "message":"<tiếng Việt>"}
```

**Định dạng lỗi chung (non-SSE):** `{"error": {"code": "FILE_TOO_LARGE", "message": "<tiếng Việt>"}}`

## 9. Pipeline RAG

### 9.1 Trích xuất văn bản (parsing)

| Loại | Thư viện | Vị trí lưu |
|---|---|---|
| PDF | `pypdfium2` (lấy chữ + phát hiện ảnh + render trang), OCR bằng Gemini (9.1.1) | `page` (bắt đầu từ 1) |
| DOCX | `python-docx` (đoạn văn + bảng) | — |
| XLSX | `openpyxl` (read_only, data_only); mỗi dòng → `"Cột A: giá trị; Cột B: giá trị"` dùng dòng đầu làm tiêu đề | `sheet` |
| TXT / MD | đọc UTF-8 (lỗi thì thử `utf-8-sig`, rồi báo `failed`) | — |

Chuẩn hóa: Unicode NFC (quan trọng cho tiếng Việt), gộp khoảng trắng thừa.

#### 9.1.1 OCR cho PDF

- Một trang PDF **cần OCR** khi: lớp chữ có < `OCR_MIN_CHARS = 50` ký tự (trang scan), **hoặc** trang có ảnh chiếm ≥ `OCR_MIN_IMAGE_AREA = 0.1` (10%) diện tích trang (ảnh có thể chứa chữ).
- Cách OCR: render trang thành ảnh PNG 200 DPI bằng `pypdfium2`, gửi cho Gemini (`OCR_MODEL`, mặc định `gemini-3.5-flash-lite`) với yêu cầu "chép lại nguyên văn toàn bộ chữ trên trang, giữ nguyên tiếng Việt có dấu, bảng chuyển thành dạng dòng; không có chữ thì trả về rỗng".
- Kết quả OCR **thay thế** lớp chữ của trang đó (vì Gemini đọc cả trang, gồm cả chữ thường lẫn chữ trong ảnh), để không bị lặp nội dung.
- Chunk từ trang OCR có cờ `ocr = true`; trích dẫn hiển thị thêm nhãn "OCR".
- Giới hạn: tối đa `MAX_OCR_PAGES = 100` trang OCR mỗi tài liệu; vượt quá → các trang còn lại bỏ qua, tài liệu vẫn `ready` kèm cảnh báo "Chỉ OCR 100 trang đầu".
- Gọi tuần tự, thử lại tối đa 3 lần khi lỗi 429/5xx. Một trang OCR lỗi hẳn → bỏ trang đó, ghi cảnh báo; không làm hỏng cả tài liệu.
- Không dùng Tesseract (tránh cài thêm gói hệ thống và gói ngôn ngữ tiếng Việt vào Docker).

### 9.2 Chia đoạn (chunking)

- Chia theo ký tự, ưu tiên ranh giới đoạn văn → câu → khoảng trắng.
- `CHUNK_SIZE = 1000` ký tự, `CHUNK_OVERLAP = 150` ký tự (cấu hình qua env).
- Không chunk vượt qua ranh giới trang (PDF) hoặc sheet (XLSX), để trích dẫn chính xác.
- Tự viết hàm chia (~40 dòng), không dùng LangChain/LlamaIndex.

### 9.3 Embedding

- Model: `gemini-embedding-001`, `output_dimensionality = 768` (cấu hình qua env `EMBEDDING_MODEL`, `EMBEDDING_DIM`).
- Tài liệu: `task_type = RETRIEVAL_DOCUMENT`; câu hỏi: `task_type = RETRIEVAL_QUERY`.
- Chuẩn hóa vector (L2) vì dùng chiều 768.
- Gửi theo lô (batch ≤ 100 chunk/lần), thử lại tối đa 3 lần khi lỗi 429/5xx.
- SDK: `google-genai`.

### 9.4 Truy xuất (retrieval) — hybrid search

Kết hợp tìm theo nghĩa (vector) và tìm theo từ khóa (full-text), cả hai đều trong PostgreSQL, không thêm service.

1. **Vector:** nhúng câu hỏi → lấy top `CANDIDATES = 20` chunk theo cosine distance (pgvector, HNSW).
2. **Từ khóa:** chỉ tìm các **mã/số** trong câu hỏi (từ có chứa chữ số, ví dụ `HĐ-2024-0815`, `2024`), nối bằng OR, qua `websearch_to_tsquery('simple', …)` trên cột `content_tsv` → lấy top 20 theo `ts_rank_cd`. Câu hỏi không có mã/số thì chỉ dùng vector. Lý do (test với key thật 2026-12-09): khi OR toàn bộ từ, các từ thông dụng ("how", "is", "bao", "nhiêu"…) khớp hàng loạt chunk của tài liệu lớn, đẩy chunk đúng của vector ra khỏi top K. Cấu hình `simple` (không stemming) vì Postgres không có từ điển tiếng Việt.
3. **Gộp bằng RRF** (Reciprocal Rank Fusion): `score = Σ 1/(60 + rank)` trên hai danh sách → lấy top `TOP_K = 6`.
4. **Không tìm thấy** (FR-CHAT-7) khi: chunk vector tốt nhất có độ tương đồng < `MIN_SCORE = 0.5` **và** không có **mã/số** nào trong câu hỏi (từ có chứa chữ số, ví dụ `HĐ-2024-0815`, `2024`) xuất hiện trong tài liệu. (Giá trị khởi điểm, sẽ chỉnh khi thử với tài liệu thật.)
5. Câu hỏi nối tiếp: dùng câu hỏi hiện tại (không viết lại câu hỏi bằng LLM, giữ đơn giản).
6. Tất cả gói trong **một câu SQL** (2 CTE + gộp RRF) ở `services/retrieval.py`.
7. `score` trả về trong trích dẫn = điểm RRF; kèm `vector_similarity` để debug.

### 9.5 Prompt

- Model chat: `gemini-3.5-flash-lite` (cấu hình qua env `CHAT_MODEL`). Đổi từ `gemini-3.8-flash` ngày 2026-12-09: khi test với key thật, 3.8 mất 50–180 giây mới ra token đầu và hay lỗi 503 do Google quá tải; flash-lite chỉ mất khoảng 1 giây.
- System prompt (tóm tắt): chỉ trả lời dựa trên các nguồn đánh số; ghi `[n]` sau mỗi ý lấy từ nguồn n; nếu nguồn không chứa câu trả lời thì nói không tìm thấy, không dùng kiến thức chung; trả lời bằng ngôn ngữ của câu hỏi; không bịa trích dẫn.
- Nội dung gửi: system prompt + tối đa 6 tin nhắn trước + khối `NGUỒN:` gồm `[n] (tên file, trang/sheet) nội dung chunk` + câu hỏi.
- `temperature = 0.2`.

### 9.6 Trích dẫn

- Sau khi stream xong, backend tìm các `[n]` trong câu trả lời, lọc danh sách nguồn, lưu vào `messages.citations` và gửi trong sự kiện `done`.

### 9.7 Bộ đánh giá tìm kiếm (EVAL)

- **FR-EVAL-1** Thư mục `backend/eval/` gồm: `docs/` (tài liệu thật của Allen), `questions.json` (Allen soạn), `run_eval.py`, `questions.example.json` (3 câu minh họa định dạng).
- **FR-EVAL-1b** Vì repo public và tài liệu là dữ liệu thật: `eval/docs/`, `eval/questions.json` và `eval/results/` nằm trong `.gitignore`, **không bao giờ commit**. Chỉ commit `run_eval.py` và `questions.example.json`. README chỉ ghi con số tổng hợp (recall, MRR), không ghi nội dung câu hỏi.
- **FR-EVAL-2** `questions.json`: danh sách `{ "id", "question", "lang": "vi|en", "expected": [{ "filename", "page"?, "sheet"? }] }`. Tối thiểu **20 câu**, có cả tiếng Việt và tiếng Anh, có câu hỏi về mã số/tên riêng, câu hỏi chéo ngôn ngữ, câu hỏi về nội dung OCR, và ≥ 2 câu không có đáp án (`expected: []`) để kiểm tra "không tìm thấy".
- **FR-EVAL-3** `run_eval.py` dùng một database riêng (`rag_eval`), nạp tài liệu trong `docs/` qua đúng pipeline của app, chạy từng câu qua **chỉ phần retrieval** (không gọi LLM trả lời).
- **FR-EVAL-4** Một câu tính là trúng nếu ít nhất một chunk thuộc nguồn `expected` (đúng file, đúng trang/sheet nếu có) nằm trong top `TOP_K`. Câu `expected: []` trúng khi hệ thống trả "không tìm thấy".
- **FR-EVAL-5** Kết quả in ra: **recall@K**, **MRR**, tỉ lệ đúng cho câu "không tìm thấy", danh sách câu trượt; tham số `--mode vector|hybrid` để so sánh hai cách tìm. Lưu kết quả vào `backend/eval/results/<ngày>.json`.
- **FR-EVAL-6** Chạy thủ công: `docker compose run --rm backend python -m eval.run_eval`. Không chạy trong CI (cần Gemini để embed).
- Mục tiêu khởi điểm: recall@6 ≥ 80% ở chế độ hybrid. Kết quả vector vs hybrid ghi vào README.

## 10. Xử lý lỗi

| Tình huống | Mã | HTTP | Thông báo UI |
|---|---|---|---|
| Sai định dạng file | `UNSUPPORTED_FILE_TYPE` | 400 | Định dạng file không được hỗ trợ |
| File quá lớn | `FILE_TOO_LARGE` | 413 | File vượt quá giới hạn … MB |
| File trùng | `DUPLICATE_DOCUMENT` | 409 | Tài liệu đã tồn tại |
| Không trích được chữ | `NO_TEXT_EXTRACTED` | (status `failed`) | Không trích xuất được văn bản |
| Không tìm thấy id | `NOT_FOUND` | 404 | Không tìm thấy |
| Câu hỏi rỗng / > 2000 ký tự | `INVALID_QUESTION` | 422 | Câu hỏi không hợp lệ |
| Chưa có tài liệu sẵn sàng | `NO_DOCUMENTS` | SSE `error` | Bạn chưa có tài liệu nào sẵn sàng |
| Gemini lỗi / hết quota | `LLM_ERROR` | SSE `error` / 502 | Dịch vụ AI đang lỗi, thử lại sau |
| Thiếu `GEMINI_API_KEY` | — | backend không khởi động, log rõ lý do | — |

Lỗi trong lúc stream: gửi `event: error`, lưu phần đã có (nếu có) của câu trả lời.

## 11. Cấu trúc thư mục

```
bilingual-doc-qa-rag/
├── spec.md
├── README.md
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic/
│   ├── app/
│   │   ├── main.py          # tạo app, CORS, router
│   │   ├── config.py        # đọc env (pydantic-settings)
│   │   ├── api/             # documents.py, conversations.py, health.py
│   │   ├── services/        # storage.py, gemini.py (client + thử lại), ocr.py, parsing.py, chunking.py, embedding.py, ingestion.py, retrieval.py, chat.py
│   │   ├── db/              # models.py, session.py
│   │   └── schemas.py       # Pydantic request/response
│   ├── eval/            # docs/, questions.json, run_eval.py, results/
│   └── tests/
└── frontend/
    ├── Dockerfile
    ├── package.json
    └── src/
        ├── app/             # page.tsx (chat), documents/page.tsx
        ├── components/      # ChatWindow, MessageList, CitationPopover, ConversationSidebar, UploadDropzone, DocumentTable
        │   └── ui/          # component sinh bởi shadcn/ui (6.1)
        └── lib/             # api.ts, sse.ts, strings.ts
```

## 12. Cấu hình (`.env.example`)

```
GEMINI_API_KEY=
CHAT_MODEL=gemini-3.5-flash-lite
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIM=768
OCR_MODEL=gemini-3.5-flash-lite
OCR_MIN_CHARS=50
OCR_MIN_IMAGE_AREA=0.1
MAX_OCR_PAGES=100
CHUNK_SIZE=1000
CHUNK_OVERLAP=150
TOP_K=6
CANDIDATES=20
MIN_SCORE=0.5
MAX_UPLOAD_MB=20
ACCESS_KEY=
DATABASE_URL=postgresql+psycopg://rag:rag@db:5432/rag
```

## 13. Cách chạy

```bash
cp .env.example .env      # điền GEMINI_API_KEY
docker compose up --build
# Frontend: http://localhost:3000   Backend docs: http://localhost:8000/docs
```

Migration chạy tự động khi backend khởi động (`alembic upgrade head`).

## 14. Tiêu chí nghiệm thu

- **AC-DOC-1** Upload 1 file mỗi loại (PDF, TXT, MD, DOCX, XLSX) → cả 5 chuyển sang `ready`, `chunk_count > 0`.
- **AC-DOC-6** Upload một PDF scan tiếng Việt (không có lớp chữ) → `ready`; hỏi về nội dung trong đó → trả lời đúng, trích dẫn đúng trang, có nhãn "OCR".
- **AC-DOC-7** Upload PDF có chữ thường + một ảnh chụp bảng/biển hiệu có chữ → nội dung trong ảnh hỏi được.
- **AC-DOC-2** Upload `.png` → bị từ chối, hiện "Định dạng file không được hỗ trợ".
- **AC-DOC-3** Upload file lớn hơn giới hạn → bị từ chối với thông báo đúng.
- **AC-DOC-4** Upload lại cùng một file → báo "Tài liệu đã tồn tại".
- **AC-DOC-5** Xóa tài liệu → biến mất khỏi danh sách, bảng `chunks` không còn dòng nào của nó, file gốc bị xóa khỏi đĩa.
- **AC-CHAT-1** Hỏi một câu có trong tài liệu → chữ hiện dần (không hiện một lần cả khối), câu trả lời đúng nội dung.
- **AC-CHAT-7** Hỏi chính xác một mã/số hiệu xuất hiện trong tài liệu (ví dụ "HĐ-2024-0815") → chunk chứa mã đó nằm trong nguồn được trích dẫn.
- **AC-CHAT-2** Hỏi tiếng Việt về tài liệu tiếng Anh (và ngược lại) → vẫn tìm đúng đoạn.
- **AC-CHAT-3** Hỏi câu không có trong tài liệu (ví dụ "Thủ đô của Pháp là gì?" với tài liệu không liên quan) → trả lời là không tìm thấy trong tài liệu, không có trích dẫn.
- **AC-CHAT-4** Chưa có tài liệu → hiện "Bạn chưa có tài liệu nào sẵn sàng", không gọi Gemini.
- **AC-CHAT-5** Câu hỏi nối tiếp ("còn cái thứ hai thì sao?") được hiểu theo ngữ cảnh.
- **AC-CHAT-6** Bấm "Dừng" → stream ngừng, phần đã có được lưu.
- **AC-CITE-1** Câu trả lời có `[n]`; bấm vào hiện đúng tên file, trang (PDF) hoặc sheet (XLSX) và đoạn trích chứa thông tin.
- **AC-CITE-2** Xóa tài liệu đã được trích dẫn → mở lại hội thoại cũ vẫn thấy đoạn trích + nhãn "Tài liệu đã bị xóa".
- **AC-CONV-1** Tải lại trang → hội thoại vẫn còn, mở ra thấy đủ tin nhắn và trích dẫn.
- **AC-CONV-2** Đổi tên và xóa hội thoại hoạt động, có xác nhận khi xóa.
- **AC-CI-1** Mở PR → GitHub Actions chạy lint + test + build, tất cả xanh mà không cần `GEMINI_API_KEY`.
- **AC-EVAL-1** `run_eval.py --mode vector` và `--mode hybrid` đều chạy hết 20+ câu, in recall@K, MRR và danh sách câu trượt.
- **AC-EVAL-2** Chế độ hybrid đạt recall@6 ≥ 80%; nếu chưa đạt, ghi lại kết quả và nguyên nhân trong PR thay vì hạ mục tiêu.
- **AC-RUN-1** Từ repo sạch: `cp .env.example .env`, điền key, `docker compose up --build` → app dùng được, không cần bước thủ công nào khác.

## 15. Quy trình làm việc

- Hai nhánh cố định (Allen chốt 2026-12-09): **`d_dev`** là nhánh phát triển; **`main`** là nhánh ổn định (vai trò "master", không đổi tên). Mỗi tính năng một nhánh `feat/<tên>` tách từ `d_dev`, mở PR vào `d_dev`. Claude tự review, test, CI xanh thì squash merge vào `d_dev`. Đưa `d_dev` lên `main` chỉ khi Allen yêu cầu.
- Nhánh `main` và `d_dev` luôn chạy được.
- Mỗi PR ghi rõ các ID yêu cầu (FR-…/AC-…) mà nó thực hiện.
- **Commit theo [Conventional Commits](https://www.conventionalcommits.org/):** `<type>(<scope>): <mô tả ngắn>`, viết tiếng Anh, thể mệnh lệnh, không chấm cuối.
  - `type`: `feat` (tính năng), `fix` (sửa lỗi), `docs` (tài liệu, spec), `test`, `refactor`, `chore` (cấu hình, phụ thuộc), `ci`, `build` (Docker), `perf`, `style`.
  - `scope` (tùy chọn): `backend`, `frontend`, `db`, `rag`, `ocr`, `eval`, `spec`, `docker`.
  - Thay đổi phá vỡ tương thích: thêm `!` (ví dụ `feat(api)!: …`) và dòng `BREAKING CHANGE:` ở phần thân.
  - Ví dụ: `feat(backend): add PDF OCR via Gemini`, `fix(rag): keep chunks within page boundary`, `docs(spec): add retrieval eval section`.
- Tiêu đề PR cũng theo Conventional Commits. Merge bằng **Squash and merge** để mỗi PR thành đúng một commit sạch trên `d_dev`. Không xếp chồng PR lên nhau khi tránh được, để lịch sử thẳng.
- Tên nhánh khớp loại commit: `feat/…`, `fix/…`, `docs/…`, `spec/…`, `chore/…`.
- Đổi spec → PR riêng `spec/<tên>` trước, rồi mới code.
- Thứ tự dự kiến: (1) khung dự án + Docker + health → (2) upload & xử lý tài liệu → (3) hỏi đáp streaming + trích dẫn → (4) lịch sử hội thoại → (5) bộ đánh giá + chỉnh thông số → (6) README + ảnh demo.

## 16. Quyết định cho các câu hỏi mở (đề xuất, chờ Allen duyệt)

| # | Câu hỏi | Quyết định |
|---|---|---|
| Q-01 | Tên repo, public/private | `bilingual-doc-qa-rag`, **public** ngay từ đầu (để ghi CV); bật Secret scanning + Push protection |
| Q-02 | Phạm vi tìm kiếm | Toàn bộ tài liệu `ready` |
| Q-03 | Giới hạn file, OCR | 20 MB/file; **có OCR cho PDF** (trang scan + trang có ảnh chứa chữ) bằng Gemini — Allen chốt 2026-12-08 |
| Q-04 | Ngôn ngữ trả lời | Theo ngôn ngữ người dùng hỏi — Allen chốt |
| Q-05 | Không tìm thấy thông tin | Nói rõ không tìm thấy, không dùng kiến thức chung |
| Q-06 | Hiển thị trích dẫn | `[n]` bấm được → popover; danh sách nguồn dưới câu trả lời — Allen chốt |
| Q-07 | Trích dẫn khi tài liệu bị xóa | Giữ đoạn trích đã lưu + nhãn "Tài liệu đã bị xóa" |
| Q-08 | Test & CI | pytest (mock Gemini) + GitHub Actions trên mỗi PR |
| Q-10 | Hybrid search | Có: vector + full-text Postgres, gộp RRF — Allen chốt 2026-12-08 |
| Q-11 | Redis, MinIO | Không dùng trong MVP, để sau — Allen chốt 2026-12-08 |
| Q-12 | Bộ đánh giá tìm kiếm | Có (mục 9.7) — Allen chốt 2026-12-08 |
| Q-13 | Ai soạn tài liệu + câu hỏi đánh giá? | Allen dùng tài liệu thật, tự soạn câu hỏi; không commit lên repo — Allen chốt 2026-12-08 |
| Q-14 | Thư viện giao diện, phong cách | shadcn/ui; AI bắt buộc dùng taste skill khi làm UI (6.1) — Allen chốt 2026-12-09 |
| Q-09 | Ngôn ngữ tài liệu dự án | `spec.md` tiếng Việt; `README.md` tiếng Anh (portfolio) |
