import argparse
import concurrent.futures
import json
import sys
import time
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.challenge import load_challenge, ordered_queries
from app.cli import configure_utf8_stdio

BASE_URL = "http://127.0.0.1:8000"
QUERIES = Path("data/sample_queries.jsonl")


def send_request(client: httpx.Client, payload: dict) -> bool:
    try:
        start = time.perf_counter()
        r = client.post(f"{BASE_URL}/chat", json=payload)
        latency = (time.perf_counter() - start) * 1000
        if r.status_code == 200:
            cid = r.json().get('correlation_id')
            print(f"[{r.status_code}] {cid} | {payload['feature']} | {latency:.1f}ms")
            return True
        else:
            print(f"[{r.status_code}] Failure | {payload['feature']} | {latency:.1f}ms")
            return False
    except httpx.ConnectError:
        print(f"Error: Không thể kết nối tới server {BASE_URL}. Vui lòng bật server trước.")
        return False
    except Exception as e:
        print(f"Error: {e}")
        return False


def main() -> None:
    configure_utf8_stdio()
    parser = argparse.ArgumentParser()
    parser.add_argument("--concurrency", type=int, default=1, help="Number of concurrent requests")
    parser.add_argument(
        "--challenge",
        action="store_true",
        help="Dùng input chính thức trong config/challenge.json sau khi được release.",
    )
    args = parser.parse_args()

    if args.challenge:
        challenge = load_challenge()
        payloads = ordered_queries(challenge)
        print(f"Challenge: {challenge.challenge_id} | Cohort: {challenge.cohort}")
    else:
        payloads = [
            json.loads(line)
            for line in QUERIES.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    
    results: list[bool] = []
    start_total = time.perf_counter()
    with httpx.Client(timeout=30.0) as client:
        if args.concurrency > 1:
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as executor:
                futures = [executor.submit(send_request, client, payload) for payload in payloads]
                for future in concurrent.futures.as_completed(futures):
                    results.append(future.result())
        else:
            for payload in payloads:
                results.append(send_request(client, payload))

    total_time = time.perf_counter() - start_total
    success_count = sum(1 for res in results if res)
    fail_count = len(results) - success_count
    print(f"\n--- Load Test Summary ---")
    print(f"Total Requests: {len(results)}")
    print(f"Success: {success_count} | Failed: {fail_count}")
    print(f"Total Duration: {total_time:.2f}s")


if __name__ == "__main__":
    main()

