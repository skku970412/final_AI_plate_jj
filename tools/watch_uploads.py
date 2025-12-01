from __future__ import annotations

import logging
import os
import sys
import time
from typing import Set

from google.cloud import storage


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)


def main() -> int:
    bucket_name = os.getenv("BUCKET_NAME", "plate-detection-b7ac6.firebasestorage.app")
    prefix = os.getenv("UPLOAD_PREFIX", "uploads/")
    interval = float(os.getenv("POLL_INTERVAL", "10"))

    # GOOGLE_APPLICATION_CREDENTIALS should point to the service account JSON.
    if not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        logging.error("GOOGLE_APPLICATION_CREDENTIALS is not set")
        return 1

    client = storage.Client()
    bucket = client.bucket(bucket_name)
    if not bucket.exists():
        logging.error("bucket not found: %s", bucket_name)
        return 1

    seen: Set[str] = set()
    logging.info("watching bucket=%s prefix=%s every %.1fs", bucket_name, prefix, interval)

    try:
        while True:
            blobs = list(client.list_blobs(bucket, prefix=prefix))
            current = {blob.name for blob in blobs}
            new_items = sorted(current - seen)
            if new_items:
                for name in new_items:
                    logging.info("NEW upload: %s (size=%d)", name, bucket.blob(name).size or 0)
            seen = current
            time.sleep(interval)
    except KeyboardInterrupt:
        logging.info("stopped by user")
    return 0


if __name__ == "__main__":
    sys.exit(main())
