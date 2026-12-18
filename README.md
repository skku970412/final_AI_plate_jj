# 번호판 인식 API · YOLOv8 + PaddleOCR

이미지에서 번호판 위치를 찾고 문자열과 경계 상자를 반환하는 FastAPI 서비스입니다. 저장소에 [학습 가중치](models/license_plate/)와 [샘플 이미지](samples/)가 있어 저장소 워커나 카메라를 연결하기 전에 추론부터 확인할 수 있습니다.

## 이미지 한 장으로 확인하기

PaddlePaddle과 PaddleOCR의 호환 버전을 설치할 수 있는 Python 환경이 필요합니다. 최초 실행에서는 OCR 모델 다운로드가 필요할 수 있습니다.

```sh
python -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
OCR_USE_GPU=0 python sample_infer.py samples/example2.jpg
```

[CPU 테스트](scripts/run_smoke_cpu.sh)는 `bash scripts/run_smoke_cpu.sh`로 실행합니다. [테스트 코드](tests/test_smoke.py)는 두 이미지의 인식 문자열과 검출 영역이 이미지 경계 안에 있는지 검사합니다.

## HTTP로 호출하기

첫 번째 터미널에서 `python -m uvicorn app.main:app --port 8010`을 실행한 뒤 다른 터미널에서 요청합니다.

```sh
curl http://127.0.0.1:8010/healthz
curl -F "image=@samples/example2.jpg" http://127.0.0.1:8010/v1/recognize
```

번호판을 잘못 읽으면 [영역 보정 스크립트](generate_bbox_v1.py)를 실행해 `outputs/bbox_v1/`의 원본 크롭, 수평 보정 결과, OCR 시각화를 차례로 대조하세요. 검출 위치가 틀린 경우와 문자 인식이 틀린 경우를 구분할 수 있습니다.

## 스토리지 연동

[스토리지 워커](tools/storage_infer.py)는 입력 파일을 처리하고 결과를 기록한 뒤 원본을 성공 또는 실패 경로로 이동합니다. 테스트 버킷과 별도 입력 경로에서 먼저 확인하세요.

| 설정 | 용도 |
| --- | --- |
| `MODEL_PATH`, `MODEL_BASE_DIR` | YOLO 가중치와 기준 디렉터리 |
| `GOOGLE_APPLICATION_CREDENTIALS`, `BUCKET_NAME` | 로컬 서비스 계정 파일 경로와 대상 버킷 |
| `UPLOAD_PREFIX`, `PROCESSED_PREFIX`, `FAILED_PREFIX` | 입력 및 처리 상태별 경로 |
| `FIREBASE_DB_URL`, `POLL_INTERVAL` | 결과를 기록할 데이터베이스와 조회 주기 |

[모델 구현](app/model.py) · [API 정의](app/main.py) · [응답 스키마](app/schemas.py)
