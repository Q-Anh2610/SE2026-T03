<div align="center">

<img src="docs/images/logo.svg" alt="Logo Connected" width="140">

# Connected

**Tìm asset 3D bằng văn bản hoặc ảnh, không cần biết đúng tên file.**

---

[![License](https://img.shields.io/badge/LICENSE-MIT-2e7d32?style=for-the-badge)](#giấy-phép)
[![Python](https://img.shields.io/badge/PYTHON-3.13-3776ab?style=for-the-badge&logo=python&logoColor=white)](backend/README.md)
[![Node](https://img.shields.io/badge/NODE-%E2%89%A522.12-5fa04e?style=for-the-badge&logo=nodedotjs&logoColor=white)](frontend/README.md)
[![React](https://img.shields.io/badge/FRONTEND-REACT%20%2B%20TS-087ea4?style=for-the-badge&logo=react&logoColor=white)](frontend/README.md)
[![FastAPI](https://img.shields.io/badge/API-FASTAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](backend/README.md)
[![PostgreSQL](https://img.shields.io/badge/DB-POSTGRESQL-336791?style=for-the-badge&logo=postgresql&logoColor=white)](docs/guides/database.md)
[![Qdrant](https://img.shields.io/badge/VECTOR-QDRANT-dc244c?style=for-the-badge)](docs/model-card.md)
[![CI](https://img.shields.io/github/actions/workflow/status/Q-Anh2610/SE2026-T03/ci.yml?branch=main&style=for-the-badge&label=CI)](https://github.com/Q-Anh2610/SE2026-T03/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Q-Anh2610/SE2026-T03?style=for-the-badge)](https://github.com/Q-Anh2610/SE2026-T03/releases)

[Giới thiệu](#giới-thiệu) · [Tính năng](#tính-năng) · [Cài đặt](#cài-đặt) · [Công việc](#công-việc-của-nhóm) · [Tài liệu](#tài-liệu) · [Đóng góp](#đóng-góp) · [Bảo mật](#bảo-mật)

*Đồ án nhóm SE2026-T03. Mô hình dùng trong dự án thuộc các tác giả gốc: CLIP (OpenAI), SigLIP 2 (Google), E5 (Microsoft); dữ liệu asset từ Objaverse.*

![Trang chủ tìm kiếm](docs/images/demo-home.webp)

</div>

## Giới thiệu

Thư viện 3D có hàng nghìn asset, nhưng tên file thường không nói lên hình dáng. Dự án cho phép mô tả
bằng tiếng Anh ("a blue chair with wooden legs") hoặc đưa một ảnh tham chiếu, rồi trả về các asset gần
nhất theo **ảnh xem trước** và metadata. Web mặc định dùng **200 asset nội thất** lấy từ Objaverse; snapshot **1.000 asset** đã có
PostgreSQL, index CLIP/E5 và lượt đánh giá riêng.

![Kết quả tìm kiếm văn bản](docs/images/demo-results.webp)

*Truy vấn `a blue chair with wooden legs for a reading corner`, chạy trên backend CLIP thật.
Ảnh xem trước thuộc tác giả của từng asset trên Sketchfab, license theo từng asset.*

## Tính năng

- **Tìm bằng văn bản:** mô tả hình dáng, vật liệu hoặc không gian.
- **Tìm bằng ảnh:** kéo thả, dán (`Ctrl+V`) hoặc chọn ảnh JPEG/PNG, tối đa 5 MiB, mỗi chiều tối đa 4096 px.
- **Bộ lọc:** danh mục, định dạng, license, số mặt.
- **Chi tiết asset** kèm nguồn, tác giả, license và mục "Vì sao có kết quả?".
- **Feedback:** đánh giá *Phù hợp* / *Không phù hợp*, lưu cùng search event và phiên bản cấu hình.
- **Quản trị:** xem trạng thái job và reindex có kiểm soát (cần khóa quản trị).

![Trang tìm bằng ảnh](docs/images/demo-image-search.webp)

## Cách hoạt động

```mermaid
flowchart LR
    UI[Web UI<br/>React] -->|HTTP| API[FastAPI]
    API --> PG[(PostgreSQL<br/>metadata, event, feedback)]
    API --> CLIP[CLIP encoder]
    API -.->|tùy chọn| E5[E5 encoder]
    CLIP --> QD[(Qdrant<br/>vector)]
    E5 -.-> QD
    ING[Ingestion<br/>manifest → chuẩn hóa] --> PG
    ING --> CLIP
```

Truy vấn được mã hóa thành vector, so khớp trong Qdrant với bộ lọc metadata, gom theo asset
và phân trang (tối đa 200 ứng viên). Điểm CLIP là cosine; điểm RRF là tổng `1/(20 + hạng)`
nên chỉ dùng để xếp hạng, không phải xác suất hay phần trăm.

### Trạng thái tìm kiếm

| Cấu hình | Dùng ở đâu |
|---|---|
| CLIP `openai/clip-vit-base-patch32` | Mặc định cho HTTP API và giao diện |
| CLIP + E5 / RRF (k=20) | Bật tùy chọn bằng `APP_TEXT_SEARCH_SOURCE=service` và `APP_TEXT_SEARCH_MODE=rrf` |
| SigLIP 2 | Thí nghiệm so sánh với CLIP, chưa là mặc định của web |

Đánh giá trên 200 asset, 90 truy vấn (70 văn bản + 20 ảnh). Ở bước so sánh C2, nDCG@10 trung
bình trên validation là 0,5477 (CLIP) và 0,7152 (SigLIP 2). Chi tiết và giới hạn:
[Model Card](docs/model-card.md) · [Dataset Card](docs/dataset-card.md).

Trên snapshot 1.000 asset (CLIP, tập test, 9 cặp truy vấn), tiếng Anh đạt Recall@10 65,37% và
nDCG@10 67,92%; **tiếng Việt không có asset liên quan nào trong top 10**. Xem
[báo cáo K3](docs/evaluation/issue205-k3-evaluation-report.md).

## Cài đặt

### Chạy nhanh bằng Docker

Cần Git, Docker Engine (Linux containers) và Docker Compose v2 có `up --wait`.

```bash
cp -n .env.example .env     # rồi đổi POSTGRES_PASSWORD
docker compose up --build -d --wait --wait-timeout 180
```

Cổng của giao diện, API, PostgreSQL và Qdrant đặt trong `.env` (`FRONTEND_PORT`, `BACKEND_PORT`,
`POSTGRES_PORT`, `QDRANT_HTTP_PORT`); API docs ở đường dẫn `/docs` của backend.

> **Lưu ý:** cấu hình mẫu trả **kết quả tìm kiếm và feedback giả lập**, và database mới có thể rỗng.
> Tìm kiếm thật cần index Qdrant và model cache khớp phiên bản; chúng không nằm trong Git.
> Xem [hướng dẫn dựng từ máy sạch](docs/guides/docker-clean-setup-w7.md) và
> [demo offline trên laptop](docs/guides/offline-demo-v1.md).

### Demo thật snapshot 1.000 asset (#251)

Trên Windows, sau khi có Python 3.13/dependencies, Node >= 22.12,
frontend/node_modules, Chrome, Docker Desktop Linux/Compose,
image postgres:17 và artifacts/model cache đúng pins:

~~~powershell
& .\backend\.venv\Scripts\python.exe scripts/setup_real_demo.py --config '<config-local.json>'
~~~

Tạo config theo [guide demo thật](docs/guides/real-demo-setup-251.md).
Lệnh dùng PostgreSQL/index copy riêng, API/UI thật và smoke desktop/mobile.
Giữ terminal mở; Ctrl+C dừng services và giữ volume.
Đường chạy tùy chọn này giữ cấu hình dev/test hiện có.

[Contract](docs/contracts/real-demo-setup-251.md) ·
[Báo cáo local](docs/reports/issue251/real-demo-setup.md).

### Chạy để phát triển

Backend cần Python 3.13, frontend cần Node ≥ 22.12.

```bash
# Backend
cd backend
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn app.main:app --reload

# Frontend (terminal khác)
cd frontend
npm ci
npm run dev                                              # mặc định dùng mock
```

Frontend gọi backend thật khi đặt `VITE_SEARCH_MODE=api` và `VITE_API_BASE_URL` trỏ tới backend đang chạy.

```bash
cd backend && .venv/bin/python -m pytest                 # kiểm thử backend
cd frontend && npm run lint && npm run typecheck && npm test && npm run build
```

Trên Windows dùng `.venv\Scripts\python.exe`. Chi tiết:
[Backend](backend/README.md) · [Frontend](frontend/README.md) · [migration và seed](docs/guides/database.md).

## Công việc của nhóm

Quy trình: nhánh nhiệm vụ → `develop` → `main`. Bản [v1.0.0](https://github.com/Q-Anh2610/SE2026-T03/releases/tag/v1.0.0)
phát hành ngày 11/12/2026. Tiến độ từng tuần: [weekly-progress](docs/weekly-progress.md) · [đóng góp](docs/contributions.md).

| Thành viên | Phụ trách | Đã làm |
|---|---|---|
| Vũ Nguyễn Quỳnh Anh | API, database, nghiệp vụ | Contract OpenAPI, PostgreSQL + Alembic, search event, nạp 1.000 asset, tích hợp CLIP, RRF và ngưỡng vào API, điều phối phát hành |
| Trịnh Thị Thu Huyền | Ingestion, dữ liệu | Pipeline Objaverse có checksum/retry, snapshot 200 và 1.000 asset, manifest và provenance, đối chiếu DB–index, nhãn benchmark |
| Lê Thị Linh Chi | Embedding, retrieval | CLIP + Qdrant, index 1.000 asset, service RRF, so sánh SigLIP 2, Model Card, đánh giá ngưỡng ngoài miền |
| Nguyễn Văn Duy | Giao diện | Tìm văn bản/ảnh, bộ lọc, chi tiết asset, feedback, trang quản trị, hiển thị điểm RRF và trạng thái ngưỡng |
| Đoàn Thị Minh Khuê | Evaluation, E2E, CI/Docker | Benchmark 90 truy vấn, CI, Docker stack, E2E, test plan, benchmark ảnh, đánh giá trên 1.000 asset |

Các việc trên đã nằm trên `develop`; phần sau v1.0.0 chờ PR release lên `main`. Xem [ROADMAP](ROADMAP.md).

## Giới hạn hiện tại

- Dữ liệu chỉ gồm đồ nội thất; kết quả không suy ra cho miền khác.
- Tìm bằng tiếng Việt với CLIP cho kết quả kém (báo cáo K3); hãy dùng tiếng Anh.
- Ngưỡng từ chối truy vấn ngoài miền mặc định tắt, và giao diện chưa gửi `query_language` nên chưa áp dụng từ web.
- Chưa có SLA hay kiểm thử tải đồng thời. Lỗi 503 ở `qdrant_count` khi tìm bằng ảnh chưa rõ nguyên nhân
  gốc, xem [known issue](docs/release/issue170-503-known-issue.md).
- Tìm kiếm dựa trên ảnh xem trước và metadata, không phân tích mesh 3D.

## Cấu trúc repository

| Đường dẫn | Nội dung |
|---|---|
| `frontend/` | Giao diện web |
| `backend/` | API, ingestion, embedding, search |
| `evaluation/` | Benchmark và cấu hình thí nghiệm |
| `data/` | Manifest, nhãn benchmark; dữ liệu lớn không nằm trong Git |
| `scripts/` | Công cụ dựng index và kiểm chứng |
| `docs/` | Yêu cầu, kiến trúc, contract, ADR, hướng dẫn |

Xem [sơ đồ thư mục và ranh giới module](docs/STRUCTURE.md).

## Tài liệu

- [SRS](docs/srs.md) · [API contract](docs/contracts/api-v1.md) · [Release notes v1.0.0](docs/release/v1.0.0.md)
- [Kế hoạch](ROADMAP.md) · [Quy tắc nhánh và release](docs/BRANCHING.md) · [Hướng dẫn cho AI](AGENTS.md)

## Đóng góp

Đọc [CONTRIBUTING.md](CONTRIBUTING.md) và [quy tắc ứng xử](CODE_OF_CONDUCT.md). Không push trực tiếp `main`
hoặc `develop`; mỗi Issue dùng một nhánh ngắn và một PR.

## Bảo mật

Báo lỗ hổng theo [SECURITY.md](SECURITY.md), không đăng chi tiết công khai.

## Giấy phép

- **Mã nguồn:** giấy phép [MIT](LICENSE).
- **3D assets và ảnh xem trước:** giữ license và tác giả theo từng asset, xem [Dataset Card](docs/dataset-card.md).
  Giấy phép mã nguồn không áp dụng cho dữ liệu này.
- **Font** Be Vietnam Pro, Google Sans Flex: [SIL OFL 1.1](frontend/public/fonts/).
- **Model:** theo điều khoản của từng model, xem [Model Card](docs/model-card.md).
