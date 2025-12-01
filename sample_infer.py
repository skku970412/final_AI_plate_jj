from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.model import PlateRecognizer


def main() -> None:
    parser = argparse.ArgumentParser(description="PaddleOCR 번호판 단일 이미지 추론")
    parser.add_argument("image", help="이미지 경로")
    args = parser.parse_args()

    img_path = Path(args.image).expanduser().resolve()
    if not img_path.exists():
        raise SystemExit(f"이미지를 찾을 수 없습니다: {img_path}")

    recognizer = PlateRecognizer()
    result = recognizer.predict(img_path.read_bytes())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
