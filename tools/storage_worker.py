from __future__ import annotations

import base64
import json
import logging
import mimetypes
import os
import signal
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import partial
from typing import Optional

import requests
from google.cloud import pubsub_v1, storage


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)


@dataclass(frozen=True)
class Config:
    bucket_name: str = os.getenv("BUCKET_NAME", "plate-detection-b7ac6.firebasestorage.app")
    prefix: str = os.getenv("UPLOAD_PREFIX", "uploads/")
    processed_prefix: str = os.getenv("PROCESSED_PREFIX", "processed/")
    subscription: str = os.getenv("SUBSCRIPTION_ID", "")
    backend_recog_url: str = os.getenv("BACKEND_RECOG_URL", "http://127.0.0.1:8000/api/license-plates")
    backend_match_url: str = os.getenv("BACKEND_MATCH_URL", "http://127.0.0.1:8000/api/plates/match")
    request_timeout: float = float(os.getenv("REQUEST_TIMEOUT", "30"))


def _guess_mime(path: str) -> str:
    mime, _ = mimetypes.guess_type(path)
    return mime or "application/octet-stream"


def _download_blob(client: storage.Client, cfg: Config, name: str) -> bytes:
    bucket = client.bucket(cfg.bucket_name)
    blob = bucket.blob(name)
    if not blob.exists():
        raise FileNotFoundError(f"blob not found: {cfg.bucket_name}/{name}")
    return blob.download_as_bytes()


def _move_to_processed(client: storage.Client, cfg: Config, name: str) -> None:
    bucket = client.bucket(cfg.bucket_name)
    src_blob = bucket.blob(name)
    dst_name = f"{cfg.processed_prefix.rstrip('/')}/{os.path.basename(name)}"
    dst_blob = bucket.blob(dst_name)
    bucket.copy_blob(src_blob, bucket, new_name=dst_name)
    src_blob.delete()
    logging.info("moved to processed: %s", dst_name)


def _call_backend(cfg: Config, filename: str, content: bytes) -> Optional[str]:
    files = {
        "image": (filename, content, _guess_mime(filename)),
    }
    logging.info("sending to backend recog: %s", cfg.backend_recog_url)
    resp = requests.post(cfg.backend_recog_url, files=files, timeout=cfg.request_timeout)
    resp.raise_for_status()
    data = resp.json()
    plate = data.get("plate") or data.get("result", {}).get("plate")
    if not plate:
        logging.warning("no plate found in response: %s", data)
        return None

    payload = {
        "plate": plate,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    logging.info("sending match request for plate=%s", plate)
    match_resp = requests.post(cfg.backend_match_url, json=payload, timeout=cfg.request_timeout)
    match_resp.raise_for_status()
    return plate


def _handle_message(cfg: Config, storage_client: storage.Client, message: pubsub_v1.subscriber.message.Message) -> None:
    try:
        payload = json.loads(base64.b64decode(message.data).decode("utf-8"))
    except Exception as exc:  # pylint: disable=broad-except
        logging.exception("failed to decode message: %s", exc)
        message.nack()
        return

    name = payload.get("name") or payload.get("objectId")
    bucket = payload.get("bucket")
    if not name or not bucket:
        logging.warning("missing name/bucket in message: %s", payload)
        message.ack()
        return

    if bucket != cfg.bucket_name:
        logging.info("skip other bucket %s", bucket)
        message.ack()
        return

    if not name.startswith(cfg.prefix):
        logging.info("skip object outside prefix: %s", name)
        message.ack()
        return

    logging.info("processing %s/%s", bucket, name)

    try:
        content = _download_blob(storage_client, cfg, name)
        plate = _call_backend(cfg, os.path.basename(name), content)
        _move_to_processed(storage_client, cfg, name)
        message.ack()
        logging.info("done %s plate=%s", name, plate)
    except Exception as exc:  # pylint: disable=broad-except
        logging.exception("error processing %s: %s", name, exc)
        message.nack()


def main() -> int:
    cfg = Config()
    if not cfg.subscription:
        logging.error("SUBSCRIPTION_ID is required")
        return 1

    storage_client = storage.Client()
    subscriber = pubsub_v1.SubscriberClient()
    streaming_pull_future = subscriber.subscribe(
        cfg.subscription, callback=partial(_handle_message, cfg, storage_client)
    )

    logging.info("listening on subscription %s (bucket=%s, prefix=%s)", cfg.subscription, cfg.bucket_name, cfg.prefix)

    def _shutdown(signum, _frame):
        logging.info("received signal %s, stopping...", signum)
        streaming_pull_future.cancel()

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    try:
        streaming_pull_future.result()
    except KeyboardInterrupt:
        pass
    except Exception as exc:  # pylint: disable=broad-except
        logging.exception("stream error: %s", exc)
        return 1
    finally:
        subscriber.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
