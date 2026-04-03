# Project Structure

## Root layout

```text
leaf-check-ai/
├── backend/
├── docs/
├── frontend/
├── scripts/
├── Makefile
├── backendw
├── backendw.ps1
├── flutterw
└── flutterw.ps1
```

## Thu muc can giu lai

Nhung thu muc sau la nguon su that cua du an va khong duoc xoa khi cleanup:

- `backend/dataset/`
- `backend/model_weights/`
- `backend/training_data/`
- `backend/data_community/`
- `backend/leaf_check.db`

## Backend

```text
backend/
├── app/
│   ├── api/          # endpoint FastAPI
│   ├── core/         # config, security
│   ├── db/           # session va base
│   ├── models/       # bang DB
│   ├── schemas/      # request/response schema
│   ├── services/     # diagnosis, training, chatbot, knowledge, review
│   ├── static/       # uploads, js, css, favicon
│   ├── templates/    # admin web va page templates
│   └── utils/        # observability, image helpers, time utils
├── data_community/
├── dataset/
├── model_weights/
├── scripts/
├── tests/
├── training_data/
├── .env
├── .env.example
├── main.py
└── requirements.txt
```

## Frontend

```text
frontend/
├── assets/
├── lib/
│   ├── core/
│   ├── models/
│   ├── screens/
│   ├── utils/
│   └── widgets/
└── web/
```

## Scripts o root

- `scripts/setup_ubuntu_22_04.sh`: setup local cho Ubuntu 22.04
- `scripts/setup_windows.ps1`: setup local cho Windows PowerShell
- `scripts/clean_project.sh`: cleanup nhanh cho Linux/macOS
- `scripts/clean_project.ps1`: cleanup nhanh cho Windows

## Wrapper chay nhanh

- `./backendw` hoac `.\backendw.ps1`
- `./flutterw` hoac `.\flutterw.ps1`

## Tai lieu

- [PRODUCT_OVERVIEW.md](PRODUCT_OVERVIEW.md)
- [SETUP_UBUNTU_22_04.md](SETUP_UBUNTU_22_04.md)
- [SETUP_WINDOWS.md](SETUP_WINDOWS.md)
- [OPERATIONS.md](OPERATIONS.md)
- [AI_VALIDATION.md](AI_VALIDATION.md)
