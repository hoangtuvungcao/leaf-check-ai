# AI Validation

## 1. Diagnosis pipeline

Pipeline hien tai:

1. `quality-check`
2. `classify`
3. `top-k`
4. `abstain/review-required`

Neu anh qua toi, qua mo, qua nho hoac confidence khong on dinh, he thong se yeu cau review thay vi co gang chot sai.

## 2. Chatbot pipeline

Pipeline hien tai:

1. `router`
2. `retrieval`
3. `generation`

Route chinh:

- `kb`
- `clarify`
- `kb_comparison`
- `general_agri`
- `gemini`
- `reject`

## 3. Regression co san

### Chatbot

Manual + generated regression:

```bash
cd backend
.venv/bin/python scripts/test_chatbot_regression.py --manual-only
.venv/bin/python scripts/test_chatbot_regression.py --generated-count 2000
```

Neu muon test live Gemini:

```bash
cd backend
.venv/bin/python scripts/test_chatbot_regression.py --generated-count 2000 --live-gemini
```

### Predict

Regression predict voi anh holdout co dinh:

```bash
cd backend
.venv/bin/python scripts/test_predict_regression.py
```

Metric promotion quan trong cua training van la `macro_f1`.

### Unit va integration

```bash
cd backend
.venv/bin/python -m unittest \
  backend.tests.test_ai_quality_gate \
  backend.tests.test_chatbot_focus \
  backend.tests.test_api_integration \
  backend.tests.test_repository_smoke
```

## 4. Muc tieu validation truoc khi release

- Chatbot offline regression pass
- Predict regression pass
- Smoke check pass
- Backend compile pass
- Worker boot pass
- Frontend boot pass

## 5. Gioi han hien tai

- Regression predict van dua tren dataset va holdout noi bo
- Observability chua luu ben vung qua restart
- Live Gemini regression phu thuoc API key va network

## 6. Huong phat trien tiep

- Mo rong predict regression ra tap anh ngoai dataset da duoc gan nhan
- Dua live Gemini regression vao CI nightly
- Them dashboard canh bao cho image quality issue va chatbot route drift
