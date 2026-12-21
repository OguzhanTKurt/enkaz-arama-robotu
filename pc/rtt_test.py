#!/usr/bin/env python3
"""Komut kanalı gecikme ve kayıp testi (operatör PC tarafı).

Pi'deki echo_server.py'ye sabit hızda numaralı UDP paketleri gönderir, geri gelen
paketlerle gidiş-dönüş süresini (RTT) ölçer. Sonunda özet yazar ve her paketi
CSV dosyasına kaydeder.

Ölçülenler:
  - RTT: ortalama, medyan, p95, p99, en kötü
  - Paket kaybı (%)
  - Jitter: RFC 3550'deki yumuşatılmış ardışık fark yöntemi (RTT farkları üzerinden)
  - Sıra dışı ve çift gelen paketler

Kullanım (varsayılan: 20 Hz, 5 dakika = 6000 paket, 64 bayt):
    python rtt_test.py
    python rtt_test.py --rate 50 --duration 600 --size 256 --label 20m-kablo
Yalnızca Python standart kütüphanesi kullanılır.
"""
import argparse
import csv
import math
import os
import socket
import struct
import threading
import time
from datetime import datetime

HEADER = struct.Struct("!IQ")  # sıra no (uint32), gönderim zamanı (ns, uint64)
LOSS_WAIT_S = 1.0              # son paketten sonra geç gelenler için bekleme


def percentile(sorted_vals, p):
    if not sorted_vals:
        return math.nan
    k = (len(sorted_vals) - 1) * p / 100.0
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi:
        return sorted_vals[int(k)]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def main() -> None:
    ap = argparse.ArgumentParser(description="UDP RTT / kayıp / jitter testi")
    ap.add_argument("--host", default="192.168.50.2", help="Pi adresi")
    ap.add_argument("--port", type=int, default=5005)
    ap.add_argument("--rate", type=float, default=20.0, help="paket/saniye")
    ap.add_argument("--duration", type=float, default=300.0, help="saniye")
    ap.add_argument("--size", type=int, default=64, help="paket boyutu (bayt, en az 12)")
    ap.add_argument("--label", default="", help="dosya adına eklenecek etiket (ör. 20m-kablo)")
    ap.add_argument("--outdir", default="olcumler", help="CSV klasörü")
    args = ap.parse_args()

    size = max(args.size, HEADER.size)
    total = int(args.rate * args.duration)
    interval_ns = int(1e9 / args.rate)
    padding = b"\x00" * (size - HEADER.size)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
    sock.settimeout(0.2)
    dest = (args.host, args.port)

    send_ns = [0] * total
    rtt_ms = [None] * total
    recv_order = []
    duplicates = 0
    stop = threading.Event()
    lock = threading.Lock()

    def receiver():
        nonlocal duplicates
        while not stop.is_set():
            try:
                data, _ = sock.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                break
            now = time.perf_counter_ns()
            if len(data) < HEADER.size:
                continue
            seq, t0 = HEADER.unpack_from(data)
            if seq >= total:
                continue
            with lock:
                if rtt_ms[seq] is not None:
                    duplicates += 1
                    continue
                rtt_ms[seq] = (now - t0) / 1e6
                recv_order.append(seq)

    rx = threading.Thread(target=receiver, daemon=True)
    rx.start()

    print(f"Hedef {dest[0]}:{dest[1]} · {args.rate:g} Hz · {args.duration:g} s · "
          f"{total} paket · {size} bayt")
    start = time.perf_counter_ns()
    next_t = start
    last_report = start
    for seq in range(total):
        while True:  # sabit aralıkla gönder (sleep + kısa bekleme)
            now = time.perf_counter_ns()
            remaining = next_t - now
            if remaining <= 0:
                break
            if remaining > 2_000_000:
                time.sleep((remaining - 1_000_000) / 1e9)
        t0 = time.perf_counter_ns()
        send_ns[seq] = t0
        try:
            sock.sendto(HEADER.pack(seq, t0) + padding, dest)
        except OSError as exc:
            print(f"Gönderim hatası (#{seq}): {exc}")
        next_t += interval_ns
        if t0 - last_report > 5e9:
            with lock:
                got = len(recv_order)
            pct = 100.0 * (seq + 1) / total
            print(f"  %{pct:5.1f} · gönderilen {seq + 1} · alınan {got}", flush=True)
            last_report = t0

    time.sleep(LOSS_WAIT_S)
    stop.set()
    rx.join(timeout=1)
    sock.close()

    # --- Özet ---
    vals = [v for v in rtt_ms if v is not None]
    received = len(vals)
    lost = total - received
    srt = sorted(vals)
    jitter = 0.0
    prev = None
    for v in rtt_ms:
        if v is None:
            continue
        if prev is not None:
            jitter += (abs(v - prev) - jitter) / 16.0
        prev = v
    out_of_order = sum(1 for a, b in zip(recv_order, recv_order[1:]) if b < a)

    summary = {
        "gonderilen": total,
        "alinan": received,
        "kayip": lost,
        "kayip_yuzde": 100.0 * lost / total if total else math.nan,
        "rtt_ort_ms": sum(vals) / received if received else math.nan,
        "rtt_medyan_ms": percentile(srt, 50),
        "rtt_p95_ms": percentile(srt, 95),
        "rtt_p99_ms": percentile(srt, 99),
        "rtt_max_ms": srt[-1] if srt else math.nan,
        "rtt_min_ms": srt[0] if srt else math.nan,
        "jitter_ms": jitter,
        "sira_disi": out_of_order,
        "cift": duplicates,
    }

    print("\n=== Özet ===")
    print(f"Paket      : {total} gönderildi, {received} alındı, "
          f"{lost} kayıp (%{summary['kayip_yuzde']:.3f})")
    print(f"RTT (ms)   : ort {summary['rtt_ort_ms']:.3f} · medyan {summary['rtt_medyan_ms']:.3f} · "
          f"p95 {summary['rtt_p95_ms']:.3f} · p99 {summary['rtt_p99_ms']:.3f} · "
          f"min {summary['rtt_min_ms']:.3f} · maks {summary['rtt_max_ms']:.3f}")
    print(f"Jitter     : {summary['jitter_ms']:.3f} ms (RFC 3550 yöntemi)")
    print(f"Sıra dışı  : {out_of_order} · çift: {duplicates}")
    hedef_rtt = summary["rtt_p95_ms"] < 50
    hedef_kayip = summary["kayip_yuzde"] < 0.1
    print(f"Hedefler   : p95 RTT < 50 ms → {'OK' if hedef_rtt else 'KALDI'} · "
          f"kayıp < %0,1 → {'OK' if hedef_kayip else 'KALDI'}")

    # --- CSV ---
    os.makedirs(args.outdir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    label = f"_{args.label}" if args.label else ""
    path = os.path.join(args.outdir, f"rtt_{stamp}{label}.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["sira", "gonderim_s", "rtt_ms"])
        for seq in range(total):
            t = (send_ns[seq] - start) / 1e9
            r = rtt_ms[seq]
            w.writerow([seq, f"{t:.6f}", "" if r is None else f"{r:.4f}"])
    with open(path.replace(".csv", "_ozet.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metrik", "deger"])
        w.writerow(["host", args.host])
        w.writerow(["hiz_hz", args.rate])
        w.writerow(["sure_s", args.duration])
        w.writerow(["boyut_bayt", size])
        for k, v in summary.items():
            w.writerow([k, f"{v:.4f}" if isinstance(v, float) else v])
    print(f"Kayıt      : {path}")


if __name__ == "__main__":
    main()
