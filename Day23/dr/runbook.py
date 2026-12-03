"""BƯỚC 3c — SINH VIÊN VIẾT. Tự động hoá runbook §4 "Runbook: Region Chính Down".

7 bước trên slide, mỗi bước 1 dòng log có ts. Log này CHÍNH LÀ timeline của postmortem.
  1 xac_nhan_outage          — probe cả 2 region, đừng tin 1 lần fail (dùng nhiều lần
                              hoặc gọi health_checker.probe nếu đã viết xong 3a)
  2 thong_bao_incident       — ts của dòng này là mốc "operator biết tin", LUÔN LUÔN
                              SAU t_outage trong chaos-events (không thể trùng — operator
                              không thể biết ngay giây outage xảy ra). Ghi cả 2 ts vào
                              log để postmortem tính được "độ trễ thông báo".
  3 scale_gpu_pool           — gọi HÀM `failover.failover(...)` MỘT LẦN DUY NHẤT. Hàm
                              đó tự làm đủ 5 bước con (verify/restore/scale/wait/cutover)
                              và tự ghi log riêng vào reports/failover-events.jsonl.
  4 verify_state_replica     — KHÔNG gọi lại failover — chỉ ĐỌC kết quả (vector count +
                              weights ở region phụ) từ dict mà bước 3 trả về, để log vào
                              runbook-run.jsonl cho postmortem đọc 1 chỗ duy nhất.
  5 dns_cutover              — cũng chỉ đọc lại: kết quả cutover có ok hay không.
  6 verify_golden_signals    — 10 request thật vào region phụ: p95 latency + error rate
  7 post_incident            — elapsed_s + lệnh đo RTO

BÁN TỰ ĐỘNG, KHÔNG FULL-AUTO (§4: "failover đầu tiên nên là bán tự động — alert +
1-click confirm — tránh flapping gây failover 2 chiều liên tục"). Mặc định phải hỏi
người vận hành confirm; --auto chỉ dùng trong CI/khi chấm điểm.

Chạy:  python dr/runbook.py --primary a --target b --backend fs
"""
import argparse
import json
import os
import pathlib
import sys
import time

import httpx

sys.path.insert(0, ".")
from dr import failover as fo  # noqa: E402
from dr import health_checker as hc  # noqa: E402

LOG = pathlib.Path("reports/runbook-run.jsonl")
URL = {"a": "http://127.0.0.1:8001", "b": "http://127.0.0.1:8002"}
EDGE_URL = os.environ.get("EDGE_URL", "http://127.0.0.1:8080/v1/infer")


def step(n, name, **kw):
    """Ghi 1 dòng {ts, iso, step, name, ...} vào LOG."""
    LOG.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": time.time(), "iso": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
           "step": n, "name": name, **kw}
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print("RUNBOOK", json.dumps(rec))
    return rec


def confirm(auto: bool, msg: str) -> bool:
    """auto=True -> True; ngược lại hỏi y/N. Đừng bỏ hàm này đi."""
    if auto:
        return True
    ans = input(f"{msg} [y/N] ").strip().lower()
    return ans == "y"


HEALTH_LOG = pathlib.Path("reports/health-events.jsonl")


def _wait_for_health_alert(primary: str, max_wait: float = 40.0, poll: float = 0.5):
    """Đợi dr/health_checker.py (chạy song song, theo đúng kiến trúc §4) báo UNHEALTHY.

    Operator thật nhận tin qua alert của health checker, không tự đoán bằng vài lần
    probe riêng — nếu không, runbook có thể cutover SỚM HƠN health checker phát hiện
    (t_cutover < t_detect), là dấu hiệu "đo tay" mà tools/measure_rto.py sẽ gắn cờ.
    Nếu không có health_checker nào đang ghi log (chạy runbook.py độc lập), fallback
    về tự probe.
    """
    start_len = len(HEALTH_LOG.read_text().splitlines()) if HEALTH_LOG.exists() else 0
    t_wait_start = time.time()
    while time.time() - t_wait_start < max_wait:
        if HEALTH_LOG.exists():
            lines = HEALTH_LOG.read_text().splitlines()
            for line in lines[start_len:]:
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if (ev.get("event") == "state_change" and ev.get("region") == primary
                        and ev.get("to") == "UNHEALTHY"):
                    return ev
        time.sleep(poll)
    return None


def run(primary: str, target: str, backend: str, auto: bool) -> dict:
    """7 bước ở trên."""
    t_start = time.time()

    # 1 xac_nhan_outage — ưu tiên đợi alert thật từ dr/health_checker.py (đang chạy
    # song song); chỉ tự probe nếu không có health checker nào đang ghi log.
    alert = _wait_for_health_alert(primary)
    if alert is not None:
        checks = [{"source": "health_checker_alert", "event": alert}]
        outage_confirmed = True
    else:
        checks = []
        for _ in range(3):
            ready, reason = hc.probe(primary, timeout=2.0)
            checks.append({"source": "self_probe", "ready": ready, "reason": reason,
                           "ts": time.time()})
            if len(checks) < 3:
                time.sleep(1.0)
        fails = sum(1 for c in checks if not c.get("ready"))
        outage_confirmed = fails >= 2
    step(1, "xac_nhan_outage", region=primary, checks=checks,
         outage_confirmed=outage_confirmed)
    if not outage_confirmed:
        step(7, "post_incident", ok=False, reason="outage_khong_duoc_xac_nhan",
             elapsed_s=round(time.time() - t_start, 2))
        return {"ok": False, "reason": "outage_not_confirmed"}

    # 2 thong_bao_incident — mốc "operator biết tin", luôn sau t_outage thật
    step(2, "thong_bao_incident", region=primary,
         note="operator xac nhan outage sau khi probe lien tiep that bai")

    if not confirm(auto, f"Xac nhan failover {primary} -> {target}?"):
        step(7, "post_incident", ok=False, reason="operator_declined",
             elapsed_s=round(time.time() - t_start, 2))
        return {"ok": False, "reason": "operator_declined"}

    # 3 scale_gpu_pool — gọi failover.failover() MỘT LẦN DUY NHẤT
    fo_result = fo.failover(target, backend, wait=60.0)
    step(3, "scale_gpu_pool", target=target, ok=fo_result.get("ok"),
         aborted_at=fo_result.get("aborted_at"))

    # 4 verify_state_replica — chỉ đọc lại kết quả bước 3
    restored = fo_result.get("restored") or {}
    rpo = fo_result.get("rpo") or {}
    step(4, "verify_state_replica", target=target,
         embed_model_version=restored.get("embed_model_version"),
         rpo_seconds=rpo.get("rpo_seconds"), docs_lost=rpo.get("docs_lost"))

    # 5 dns_cutover — cũng chỉ đọc lại
    step(5, "dns_cutover", target=target, ok=fo_result.get("ok"))

    if not fo_result.get("ok"):
        step(7, "post_incident", ok=False, reason="failover_aborted",
             elapsed_s=round(time.time() - t_start, 2))
        return {"ok": False, "reason": "failover_aborted", "failover": fo_result}

    # 6 verify_golden_signals — 10 request thật vào region phụ (qua edge)
    latencies_ms = []
    errors = 0
    with httpx.Client(timeout=5.0) as c:
        for i in range(10):
            t0 = time.time()
            try:
                r = c.get(EDGE_URL, params={"q": f"hoa don thang {i % 12 + 1}"})
                latencies_ms.append((time.time() - t0) * 1000)
                if r.status_code != 200:
                    errors += 1
            except Exception:
                latencies_ms.append((time.time() - t0) * 1000)
                errors += 1
    latencies_ms.sort()
    p95_ms = latencies_ms[max(0, int(len(latencies_ms) * 0.95) - 1)] if latencies_ms else None
    step(6, "verify_golden_signals", n_requests=len(latencies_ms),
         p95_ms=round(p95_ms, 1) if p95_ms is not None else None,
         error_rate=round(errors / len(latencies_ms), 2) if latencies_ms else None)

    # 7 post_incident
    elapsed_s = round(time.time() - t_start, 2)
    step(7, "post_incident", ok=True, elapsed_s=elapsed_s,
         measure_cmd="python tools/measure_rto.py --loadgen reports/drill-2-withdr.jsonl "
                     "--target-rto 300")

    return {"ok": True, "elapsed_s": elapsed_s, "failover": fo_result}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--primary", default="a")
    p.add_argument("--target", default="b")
    p.add_argument("--backend", default="fs", choices=["fs", "minio"])
    p.add_argument("--auto", action="store_true")
    a = p.parse_args()
    print(json.dumps(run(a.primary, a.target, a.backend, a.auto), indent=2))
