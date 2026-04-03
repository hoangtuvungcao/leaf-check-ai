# Leaf-Check AI

![Leaf-Check AI Logo](frontend/assets/logo.png)

Leaf-Check AI la san pham ho tro nong nghiep gom 3 lop chinh: nhan dien benh la bang AI, chatbot tu van nong nghiep, va he thong training/review de cai thien mo hinh theo thoi gian. Repo nay da giu lai ca `dataset`, `model production`, `training artifacts` va tai lieu setup cho Ubuntu 22.04 va Windows.

## Xem nhanh giao dien

### Website

![Giao dien web](docs/images/homepage-desktop.png)

### Mobile / Responsive

![Giao dien mobile](docs/images/homepage-mobile.png)

## Xem nhanh AI output

### Ket qua train

![Ket qua train](docs/images/training-results.png)

### Confusion matrix

![Confusion matrix](docs/images/confusion-matrix.png)

### Mau prediction tren tap validation

![Validation prediction](docs/images/val-sample-prediction.jpg)

## San pham gom gi

- `backend`: FastAPI cho `auth`, `predict`, `chatbot`, `admin`, `community`, `reports`, `training worker`, `enrichment worker`
- `frontend`: Flutter cho web va mobile
- `AI diagnosis`: pipeline `quality-check -> classify -> top-k -> review-required`
- `Chatbot`: `router -> retrieval -> generation`, ho tro ca cau hoi trong dataset va cau hoi nong nghiep mo rong
- `Training system`: review queue, audit dataset, split co dinh, regression test, promote model moi khi dat metric

## Du lieu va model duoc giu trong repo

- Dataset goc: `backend/dataset/train`
- Model production: `backend/model_weights/yolo_leaf_model.pt`
- Model/phieu train tham chieu: `backend/model_weights/incremental_run`
- Training reports va audit: `backend/training_data`
- Du lieu dong gop cong dong: `backend/data_community/images`

Kich thuoc hien tai:

- `backend/dataset`: khoang `521 MB`
- `backend/model_weights`: khoang `94 MB`
- `backend/training_data`: khoang `20 MB`

## Cau truc thu muc chinh

```text
leaf-check-ai/
├── backend/        # API, AI services, workers, tests, dataset, model, training data
├── frontend/       # Flutter web/mobile app
├── docs/           # Tai lieu product-facing va setup theo OS
├── scripts/        # Script setup va cleanup portable
├── backendw        # Wrapper chay backend tren Linux/macOS
├── backendw.ps1    # Wrapper chay backend tren Windows
├── flutterw        # Wrapper chay Flutter tren Linux/macOS
└── flutterw.ps1    # Wrapper chay Flutter tren Windows
```

Chi tiet hon xem tai [Project Structure](docs/PROJECT_STRUCTURE.md).

## Chay nhanh

### Ubuntu 22.04

```bash
./scripts/setup_ubuntu_22_04.sh
./backendw --host 127.0.0.1 --port 8000 --reload
./flutterw run -d chrome
```

### Windows

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
.\backendw.ps1 --host 127.0.0.1 --port 8000 --reload
.\flutterw.ps1 run -d chrome
```

## Wrapper co san

- Backend Linux/macOS: `./backendw`
- Backend Windows: `.\backendw.ps1`
- Flutter Linux/macOS: `./flutterw`
- Flutter Windows: `.\flutterw.ps1`

## Cleanup an toan

Linux/macOS:

```bash
./scripts/clean_project.sh
```

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\clean_project.ps1
```

Lenh cleanup chi xoa cache, build va file tam. No khong xoa `dataset`, `model_weights`, `training_data` hay `data_community`.

## Tai lieu

- [Product Overview](docs/PRODUCT_OVERVIEW.md)
- [Project Structure](docs/PROJECT_STRUCTURE.md)
- [Setup Ubuntu 22.04](docs/SETUP_UBUNTU_22_04.md)
- [Setup Windows](docs/SETUP_WINDOWS.md)
- [Operations](docs/OPERATIONS.md)
- [AI Validation](docs/AI_VALIDATION.md)

## Kiem tra nhanh

```bash
python3 backend/scripts/smoke_check.py
python3 -m unittest backend.tests.test_repository_smoke
python3 -m compileall backend/app backend/scripts backend/tests
```

## Luu y van hanh

- API process khong train trong cung process
- Muon `auto training` hoat dong, can training worker dang chay
- Muon chatbot suy luan nang cao, can `GEMINI_API_KEY` hop le trong `backend/.env`
- `backend/.env.example` la mau portable cho Ubuntu va Windows
- Repo nay co kem dataset va model, nen clone/fetch se nang hon repo code thong thuong
