# Setup Ubuntu 22.04

## 1. Yeu cau

- Ubuntu `22.04`
- Python `3.12` hoac tuong thich voi repo hien tai
- Flutter SDK co san trong `PATH`
- Git

## 2. Clone du an

```bash
git clone <repo-url>
cd leaf-check-ai
```

## 3. Setup nhanh bang script

```bash
chmod +x scripts/setup_ubuntu_22_04.sh
./scripts/setup_ubuntu_22_04.sh
```

Script se:

- tao `backend/.venv`
- cai `backend/requirements.txt`
- tao `backend/.env` tu `backend/.env.example` neu chua co
- chay `flutter pub get`

## 4. Cau hinh `.env`

Chinh sua `backend/.env`:

- `GEMINI_API_KEY`
- `SECRET_KEY`
- `DATABASE_URL` neu muon doi DB
- `YOLO_MODEL_PATH` neu muon doi model production

Gia tri portable mac dinh:

- `DATABASE_URL=sqlite:///leaf_check.db`
- `YOLO_MODEL_PATH=model_weights/yolo_leaf_model.pt`

## 5. Chay backend

Tu root repo:

```bash
./backendw --host 127.0.0.1 --port 8000 --reload
```

Hoac bang Makefile:

```bash
make backend-run
```

## 6. Chay frontend

```bash
./flutterw run -d chrome
```

Hoac:

```bash
make flutter-run
```

## 7. Chay worker

Training worker:

```bash
cd backend
.venv/bin/python scripts/run_training_worker.py
```

Enrichment worker:

```bash
cd backend
.venv/bin/python scripts/run_enrichment_worker.py
```

## 8. Kiem tra nhanh

```bash
python3 backend/scripts/smoke_check.py
python3 -m unittest backend.tests.test_repository_smoke
python3 -m compileall backend/app backend/scripts backend/tests
```

## 9. Cleanup an toan

```bash
./scripts/clean_project.sh
```

Lenh nay giu lai:

- `backend/dataset`
- `backend/model_weights`
- `backend/training_data`
- `backend/data_community`

## 10. Loi thuong gap

### `No module named app`

Dung mot trong 2 cach:

```bash
./backendw --host 127.0.0.1 --port 8000 --reload
```

hoac:

```bash
cd backend
.venv/bin/python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

### `No pubspec.yaml file found`

Khong chay `flutter run` tai root repo. Dung:

```bash
./flutterw run -d chrome
```
