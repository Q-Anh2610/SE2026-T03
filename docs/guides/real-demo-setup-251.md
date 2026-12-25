# Chạy demo thật snapshot 1.000 asset — Issue #251

## 1. Chuẩn bị

Windows PowerShell; Python 3.13/backend .venv/dependencies; Node >= 22.12/npm;
frontend/node_modules; Chrome; Docker Desktop Linux containers và Compose
có up --wait; image postgres:17 đã có local.

Cài dependencies theo requirements/lockfile và hướng dẫn backend/frontend.
Setup không tự cài tool hoặc tải weights. Dùng npm.cmd nếu npm.ps1 bị chặn.

Nhận snapshot #199, gói index #218 và CLIP cache qua bàn giao được phép.
Đối chiếu [pins trong contract](../contracts/real-demo-setup-251.md);
giữ nguyên artifacts nguồn và quyền/license kèm theo.

## 2. Config local

~~~powershell
Set-Location -LiteralPath 'D:\SE\SE2026-T03'
$configPath = Join-Path $PWD.Path ('work/issue251-local-' + [guid]::NewGuid().ToString('N') + '.json')
$config = Get-Content -Raw docs/configs/real-demo-setup-251.example.json | ConvertFrom-Json
$config.inputs.snapshot_zip = Read-Host 'Duong dan tuyet doi ZIP snapshot'
$config.inputs.index_package_root = Read-Host 'Thu muc chua CHECKSUMS.sha256 va clip'
$config.inputs.model_cache_root = Read-Host 'Thu muc Hugging Face hub'
$config.output_root = Join-Path $PWD.Path ('data/processed/issue251-demo-' + [guid]::NewGuid().ToString('N'))
$config | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $configPath -Encoding utf8
Write-Host "Config: $configPath"
~~~

Ba cổng mặc định 18851/18852/18853 phải còn trống. Nếu cần đổi, sửa config
trước khi tạo run; không đổi config đã có ownership receipt.
Cache hub chứa models--openai--clip-vit-base-patch32; không chọn .locks.

## 3. Preflight

~~~powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
& .\backend\.venv\Scripts\python.exe scripts/setup_real_demo.py --config "$configPath" --preflight
if ($LASTEXITCODE -ne 0) { throw 'Preflight chua dat; chua bat demo.' }
~~~

Kỳ vọng preflight_passed và capacity.status=workspace_capacity_passed.
demo_ready=false là đúng. Dung lượng Docker VM được kiểm/chuẩn bị riêng.

## 4. Một lệnh chạy demo

~~~powershell
& .\backend\.venv\Scripts\python.exe scripts/setup_real_demo.py --config "$configPath"
~~~

Chờ DB/migration/hai lượt ingestion, runtime, frontend build, backend smoke và
sáu UI tests. Mở URL được in sau READY. Giữ terminal controller này mở;
dùng terminal khác để đọc đường dẫn ready-summary.json được in.

Kiểm demo_ready, asset_count=1000, ui_e2e_passed=6,
ingestion_rerun_verified_on_initial_load=true và original_index_package_reverified=true.
Smoke UI không phải Recall/nDCG hoặc benchmark latency.

## 5. Dừng và resume

Ctrl+C trong terminal controller. summary.json phải ghi demo_stopped, exit_code=0,
child_cleanup stopped và postgres_cleanup stopped, volume_preserved=true.
Nếu cleanup chưa xác nhận, giữ evidence và điều tra; không tự xóa volume.

Với đúng config/source/artifacts, sau khi dừng hoàn chỉnh:

~~~powershell
& .\backend\.venv\Scripts\python.exe scripts/setup_real_demo.py --config "$configPath" --resume
~~~

Resume kiểm DB chỉ đọc và chạy lại smoke/UI. Source/config/ownership đổi sẽ bị chặn.
Không sửa owner.json hoặc hash để vượt guard; dùng run mới khi kiểm mã nguồn mới.
Docs không thuộc tập mã nguồn fingerprint hiện tại của controller.

## 6. Khi lỗi

- Docker unavailable: mở Docker Desktop, đợi Linux Engine sẵn sàng.
- Cổng bận: xác định run đang dùng; chọn config/output mới nếu chạy run khác.
- Hash/cache lệch: đối chiếu bàn giao, không sửa pins hoặc tải ngầm.
- DB partial/unknown: giữ volume/logs/receipts, điều tra trước khi retry.
- Không READY: đọc stage JSON và log của chính run.
- stop_unconfirmed/stop_incomplete: chưa kết luận cleanup thành công.

## 7. Bàn giao

Gửi mã nguồn đã pin, config mẫu, cách nhận artifacts và báo cáo/evidence nhỏ đã rà.
Không gửi password/connection secrets hoặc toàn bộ runtime directory.
Logs, XML, UI traces, screenshots và ZIP nằm ngoài Git.

[Báo cáo](../reports/issue251/real-demo-setup.md).
Reproduction, CI, approval, merge và gate benchmark được xác nhận riêng.
