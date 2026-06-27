import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from faultline.core import load_manifest, assess

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = load_manifest(os.path.join(HERE, "fixtures", "manifest_before.json"))
HEAD = load_manifest(os.path.join(HERE, "fixtures", "manifest_after.json"))

def _downstream(result, model):
    for imp in result["impacts"]:
        if imp["model"] == model:
            return {d["model"]: d["severity"] for d in imp["downstream"]}
    return {}

def test_detects_removed_column():
    r = assess(BASE, HEAD)
    imp = next(i for i in r["impacts"] if i["model"] == "stg_orders")
    assert imp["removed_columns"] == ["amount"]
    assert imp["added_columns"] == ["order_amount"]

def test_explicit_reference_is_breaking():
    r = assess(BASE, HEAD)
    assert _downstream(r, "stg_orders")["orders"] == "breaking"

def test_select_star_is_warning():
    r = assess(BASE, HEAD)
    assert _downstream(r, "stg_orders")["orders_audit"] == "warning"

def test_unrelated_column_is_info():
    r = assess(BASE, HEAD)
    assert _downstream(r, "stg_orders")["order_count"] == "info"

def test_breaking_count():
    r = assess(BASE, HEAD)
    assert r["breaking_count"] == 1

if __name__ == "__main__":
    import traceback
    passed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print(f"PASS  {name}"); passed += 1
            except Exception:
                print(f"FAIL  {name}"); traceback.print_exc()
    print(f"\n{passed} tests passed")
