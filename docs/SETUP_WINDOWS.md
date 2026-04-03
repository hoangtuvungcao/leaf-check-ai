# Setup Windows

## 1. Yeu cau

- Windows 10/11
- PowerShell
- Python co `py` launcher
- Flutter SDK trong `PATH`
- Git

## 2. Clone du an

```powershell
git clone <repo-url>
cd leaf-check-ai
```

## 3. Setup nhanh bang script

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
```

Script se:

- tao `backend\.venv`
- cai package backend
- tao `backend\.env` tu `backend\.env.example` neu chua co
- chay `flutter pub get`

## 4. Cau hinh `.env`

Mo `backend\.env` va cap nhat:

- `GEMINI_API_KEY`
- `SECRET_KEY`
- `DATABASE_URL` neu can
- `YOLO_MODEL_PATH` neu can

Gia tri portable mac dinh:

- `DATABASE_URL=sqlite:///leaf_check.db`
- `YOLO_MODEL_PATH=model_weights/yolo_leaf_model.pt`

## 5. Chay backend

```powershell
.\backendw.ps1 --host 127.0.0.1 --port 8000 --reload
```

## 6. Chay frontend

```powershell
.\flutterw.ps1 run -d chrome
```

## 7. Chay worker

Training worker:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\run_training_worker.py
```

Enrichment worker:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\run_enrichment_worker.py
```

## 8. Kiem tra nhanh

```powershell
py -3 backend\scripts\smoke_check.py
py -3 -m unittest backend.tests.test_repository_smoke
py -3 -m compileall backend\app backend\scripts backend\tests
```

## 9. Cleanup an toan

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\clean_project.ps1
```

Lenh nay giu lai:

- `backend\dataset`
- `backend\model_weights`
- `backend\training_data`
- `backend\data_community`

## 10. Loi thuong gap

### `No module named app`

Dung wrapper:

```powershell
.\backendw.ps1 --host 127.0.0.1 --port 8000 --reload
```

Hoac chay trong `backend`:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

### `No pubspec.yaml file found`

Khong chay `flutter run` tai root repo. Dung:

```powershell
.\flutterw.ps1 run -d chrome
```
