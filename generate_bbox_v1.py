from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from app.model import PlateRecognizer
from app.utils import decode_image


OUTPUT_ROOT = Path("outputs/bbox_v1")
DIR_CROPS = OUTPUT_ROOT / "crops"
DIR_RECTIFIED = OUTPUT_ROOT / "rectified"
DIR_VIZ = OUTPUT_ROOT / "viz"
SAMPLES = [Path("samples/example.jpg"), Path("samples/example2.jpg")]


def ensure_dirs() -> None:
    for d in (OUTPUT_ROOT, DIR_CROPS, DIR_RECTIFIED, DIR_VIZ):
        d.mkdir(parents=True, exist_ok=True)


def rectify_plate(recognizer: PlateRecognizer, crop_bgr: np.ndarray) -> tuple[np.ndarray, bool]:
    """Use edge-based quad detection to deskew the plate crop."""

    warped, found, _, _ = recognizer._warp_plate_from_aligned(crop_bgr)
    if not found:
        return crop_bgr, False

    nonzero_ratio = float(np.count_nonzero(warped)) / float(warped.size)
    if nonzero_ratio < 0.01:
        # Fallback when warp goes out-of-bounds and returns a blank canvas.
        return crop_bgr, False

    return warped, True


def main() -> None:
    ensure_dirs()
    recognizer = PlateRecognizer()

    for img_path in SAMPLES:
        if not img_path.exists():
            print(f"skip (missing): {img_path}")
            continue

        data = img_path.read_bytes()
        rgb = decode_image(data)
        detection, _ = recognizer._detect(rgb)

        crop_bgr = cv2.cvtColor(detection.crop_rgb, cv2.COLOR_RGB2BGR)
        crop_path = DIR_CROPS / f"{img_path.stem}_crop.jpg"
        cv2.imwrite(str(crop_path), crop_bgr)

        aligned_bgr, found_quad = rectify_plate(recognizer, crop_bgr)
        rect_path = DIR_RECTIFIED / f"{img_path.stem}_rectified.jpg"
        cv2.imwrite(str(rect_path), aligned_bgr)

        prepped = recognizer._prepare_ocr_inputs(aligned_bgr)
        ocr_result = recognizer._run_ocr(prepped)
        best = ocr_result["best"]
        label = best.get("txt", "") or "plate"

        viz = aligned_bgr.copy()
        cv2.putText(
            viz,
            label,
            (10, max(40, viz.shape[0] // 12)),
            cv2.FONT_HERSHEY_SIMPLEX,
            2.0,
            (0, 255, 0),
            4,
            cv2.LINE_AA,
        )
        viz_path = DIR_VIZ / f"{img_path.stem}_ocr.jpg"
        cv2.imwrite(str(viz_path), viz)

        quad_info = "quad" if found_quad else "bbox-only"
        print(f"saved {crop_path}, {rect_path}, {viz_path} [{quad_info}] plate={label}")


if __name__ == "__main__":
    main()
