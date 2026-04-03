# Product Overview

## Muc tieu

Leaf-Check AI la san pham nhan dien benh la cay trong, ho tro nguoi dung theo 3 luong chinh:

- `Phan tich anh` de nhan dien benh tren la
- `Chatbot nong nghiep` de tra loi cau hoi co cau truc va cau hoi tu do
- `He thong cai thien AI` dua tren training worker, review queue va knowledge base

## Thanh phan san pham

### 1. Backend API

- FastAPI cho `auth`, `predict`, `chatbot`, `admin`, `reports`, `community`
- Quan ly review queue, training run, knowledge enrichment
- Luu state van hanh trong `backend/leaf_check.db`

### 2. Frontend

- Flutter cho web va mobile
- Dashboard admin, prediction UI, chat popup, history va contribution flow

### 3. AI Inference

- Model classification production tai `backend/model_weights/yolo_leaf_model.pt`
- Pipeline chan doan:
  - `quality-check`
  - `classify`
  - `top-k`
  - `abstain/review-required` neu anh khong dat chat luong hoac confidence khong on dinh

### 4. Training va cai thien AI

- `Training worker` doc queue `training_runs`
- Snapshot dataset tu:
  - `backend/dataset/train`
  - `backend/data_community/images`
- Audit, split co dinh, evaluate, promote model moi neu metric dat yeu cau

### 5. Chatbot

- Router -> retrieval -> generation
- Ho tro cac route:
  - `kb`
  - `clarify`
  - `kb_comparison`
  - `general_agri`
  - `gemini`
  - `reject`

## Nguon du lieu quan trong

- Dataset goc: `backend/dataset/train`
- Model production: `backend/model_weights/yolo_leaf_model.pt`
- Artifact train va report: `backend/training_data`
- Du lieu cong dong: `backend/data_community/images`

## Dinh huong van hanh

- Web/API process khong train trong cung process
- Training va enrichment chay bang worker rieng
- Tai lieu setup theo OS nam tai:
  - [SETUP_UBUNTU_22_04.md](SETUP_UBUNTU_22_04.md)
  - [SETUP_WINDOWS.md](SETUP_WINDOWS.md)
