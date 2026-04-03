# Operations

## Runtime can co

De he thong hoat dong day du, can 4 thanh phan:

- Backend API
- Frontend Flutter
- Training worker
- Enrichment worker

## Lenh van hanh

### Backend API

Linux:

```bash
./backendw --host 127.0.0.1 --port 8000 --reload
```

Windows:

```powershell
.\backendw.ps1 --host 127.0.0.1 --port 8000 --reload
```

### Frontend

Linux:

```bash
./flutterw run -d chrome
```

Windows:

```powershell
.\flutterw.ps1 run -d chrome
```

### Training worker

```bash
cd backend
.venv/bin/python scripts/run_training_worker.py
```

Windows:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\run_training_worker.py
```

### Enrichment worker

```bash
cd backend
.venv/bin/python scripts/run_enrichment_worker.py
```

Windows:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\run_enrichment_worker.py
```

## Health va admin

- API health: `GET /health`
- Admin dashboard: `GET /admin/`
- Training status: `GET /admin/train/status`
- Training stream: `GET /admin/train/stream`

## Cleanup policy

Xoa an toan:

- `__pycache__`
- `.pytest_cache`
- `.mypy_cache`
- `frontend/.dart_tool`
- `frontend/build`
- root `leaf_check.db` neu bi tao nham

Khong xoa:

- `backend/dataset`
- `backend/model_weights`
- `backend/training_data`
- `backend/data_community`
- `backend/leaf_check.db`

## Chay cleanup

Linux:

```bash
./scripts/clean_project.sh
```

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\clean_project.ps1
```

## Kiem tra sau cleanup

```bash
python3 backend/scripts/smoke_check.py
python3 -m unittest backend.tests.test_repository_smoke
python3 -m compileall backend/app backend/scripts backend/tests
```

## Training flow

1. User contribution va report correction vao review queue
2. Admin approve
3. Training worker lay `training_run`
4. Prepare dataset va split co dinh
5. Train, evaluate, promote neu dat metric

## Logging va observability

He thong dang co:

- runtime metrics predict/chat/training
- queue lag
- Gemini usage metadata
- recent runtime events tren admin

Day la observability in-memory, se reset khi process restart.
