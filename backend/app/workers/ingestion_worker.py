import json
import time

import redis

from app.core.config import settings
from app.services.ingestion.processor import process_source


def run_worker():
    import sys

    r = redis.from_url(settings.redis_url)
    print("Ingestion worker started, waiting for jobs...", flush=True)
    while True:
        item = r.brpop("ingestion_queue", timeout=5)
        if item:
            _, raw = item
            data = json.loads(raw)
            source_id = data["source_id"]
            print(f"Processing source {source_id}", flush=True)
            try:
                process_source(source_id)
                print(f"Completed source {source_id}", flush=True)
            except Exception as exc:
                print(f"Error processing source {source_id}: {exc}", flush=True)
        sys.stdout.flush()
        time.sleep(0.1)


if __name__ == "__main__":
    run_worker()
