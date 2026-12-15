#!/usr/bin/env python3
import math
import multiprocessing
import sys
import time

def worker(load_pct, duration_s):
    period = 0.1
    busy_t = period * (load_pct / 100.0)
    idle_t = period - busy_t
    end_time = time.monotonic() + duration_s
    x = 1.0001
    while time.monotonic() < end_time:
        t0 = time.monotonic()
        while (time.monotonic() - t0) < busy_t:
            x = math.sqrt(x * x + 1.234567) % 1000.0
        if idle_t > 0:
            time.sleep(idle_t)

if __name__ == "__main__":
    load_pct = float(sys.argv[1]) if len(sys.argv) > 1 else 50.0
    duration_s = float(sys.argv[2]) if len(sys.argv) > 2 else 20.0
    n_procs = multiprocessing.cpu_count()

    procs = [
        multiprocessing.Process(target=worker, args=(load_pct, duration_s))
        for _ in range(n_procs)
    ]
    for p in procs:
        p.start()
    for p in procs:
        p.join()
