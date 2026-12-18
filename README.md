# 번호판 인식 API · YOLOv8 + PaddleOCR

이미지에서 번호판 위치를 찾고 문자열과 경계 상자를 반환하는 FastAPI 서비스입니다. 저장소에 [학습 가중치](models/license_plate/)와 [샘플 이미지](samples/)가 있어 저장소 워커나 카메라를 연결하기 전에 추론부터 확인할 수 있습니다.

## 1. 로컬에서 검출과 OCR 분리하기

[모델](app/model.py)은 이미지에서 번호판 후보를 찾고 영역을 잘라 PaddleOCR로 읽습니다. 검출 영역이 잘못되면 올바른 문자가 OCR로 넘어가지 않으므로 이미지 한 장에서 위치부터 확인합니다.

PaddlePaddle과 PaddleOCR의 호환 버전을 설치할 수 있는 Python 환경이 필요합니다. 최초 실행에서는 OCR 모델 다운로드가 필요할 수 있습니다.

```sh
python -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
OCR_USE_GPU=0 python sample_infer.py samples/example2.jpg
```

[CPU 테스트](scripts/run_smoke_cpu.sh)는 `bash scripts/run_smoke_cpu.sh`로 실행합니다. [테스트 코드](tests/test_smoke.py)는 두 이미지의 인식 문자열과 검출 영역이 이미지 경계 안에 있는지 검사합니다.

## 2. API 요청과 응답

첫 번째 터미널에서 `python -m uvicorn app.main:app --port 8010`을 실행한 뒤 다른 터미널에서 요청합니다.

```sh
curl http://127.0.0.1:8010/healthz
curl -F "image=@samples/example2.jpg" http://127.0.0.1:8010/v1/recognize
```

| 확인 순서 | 응답 필드 | 해석 |
| --- | --- | --- |
| 1. 검출 | `bbox`, `confidence` | 검출한 영역의 좌표와 YOLO 신뢰도 |
| 2. 문자 후보 | `raw_text`, `candidates` | OCR 원문과 전처리별 후보 |
| 3. 최종 선택 | `plate`, `score` | 선택한 문자열과 후보 평가 점수 |
| 4. 지연 분석 | `timing` | 단계별 처리 시간 |

`confidence`는 검출 위치에 대한 모델 점수입니다. 문자 판독의 정확성은 최종 문자열을 정답과 별도로 비교해야 확인할 수 있습니다.

## 3. 오류를 좁히는 순서

| 증상 | 먼저 점검할 항목 |
| --- | --- |
| HTTP 415 또는 400 | 업로드가 이미지 형식인지, 파일이 비어 있는지 확인합니다. |
| HTTP 422 | 요청 필드 이름이 `image`인지, 응답의 `detail`에 어떤 입력 오류가 기록됐는지 봅니다. |
| 검출은 성공했지만 문자가 다름 | 경계 상자 안에 번호판 전체가 들어갔는지와 OCR 후보를 비교합니다. |

[보정 스크립트](generate_bbox_v1.py)를 실행하면 `outputs/bbox_v1/` 아래에 `crops/`, `rectified/`, `viz/` 결과가 생깁니다. 원본 크롭, 수평 보정 이미지, 최종 문자열을 순서대로 대조합니다.

## 4. 스토리지 연동

[스토리지 워커](tools/storage_infer.py)는 입력 파일을 처리하고 결과를 기록한 뒤 원본을 성공 또는 실패 경로로 이동합니다. 테스트 버킷과 별도 입력 경로에서 먼저 확인하세요.

| 설정 | 용도 |
| --- | --- |
| `MODEL_PATH`, `MODEL_BASE_DIR` | YOLO 가중치와 기준 디렉터리 |
| `GOOGLE_APPLICATION_CREDENTIALS`, `BUCKET_NAME` | 로컬 서비스 계정 파일 경로와 대상 버킷 |
| `UPLOAD_PREFIX`, `PROCESSED_PREFIX`, `FAILED_PREFIX` | 입력 및 처리 상태별 경로 |
| `FIREBASE_DB_URL`, `POLL_INTERVAL` | 결과를 기록할 데이터베이스와 조회 주기 |

[모델 구현](app/model.py) · [API 정의](app/main.py) · [응답 스키마](app/schemas.py)
