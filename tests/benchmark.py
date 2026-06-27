"""
B9X Faultline — large-data benchmark.
Generates synthetic dbt projects of several sizes and times the analysis,
so you can confirm accuracy + speed before deploying.

Usage:  python tests/benchmark.py
"""
import time, importlib.util, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from faultline.core import load_manifest, assess, _analyze
import tests.generate_large as gen  # reuses the generator

SIZES = [500, 2000, 5000, 10000]

def run():
    print(f"{'models':>8} | {'runtime':>9} | {'breaking':>8} | {'downstream':>10}")
    print("-" * 46)
    for n in SIZES:
        gen.main(n)                                   # writes tests/big_*_{n}.json
        b = load_manifest(f"tests/big_before_{n}.json")
        h = load_manifest(f"tests/big_after_{n}.json")
        _analyze.cache_clear()
        t = time.time(); r = assess(b, h); dt = time.time() - t
        total = sum(len(i["downstream"]) for i in r["impacts"])
        print(f"{n:>8} | {dt:>8.2f}s | {r['breaking_count']:>8} | {total:>10}")
        os.remove(f"tests/big_before_{n}.json"); os.remove(f"tests/big_after_{n}.json")
    print("\nIf every row finishes in a few seconds with sensible breaking counts,")
    print("Faultline is ready for real projects (most are 100-2,000 models).")

if __name__ == "__main__":
    run()
