"""
Faultline core — static, warehouse-free impact analysis for dbt changes.

Given two dbt manifests (the base branch and the PR branch), Faultline answers:
"What downstream models and columns will this change break?" — without ever
connecting to your warehouse. All analysis is static, from the manifest alone.
"""

from __future__ import annotations
import json
from collections import defaultdict

import sqlglot
from sqlglot import exp


# --------------------------------------------------------------------------- #
# Manifest loading
# --------------------------------------------------------------------------- #
def load_manifest(path: str) -> dict:
    """Load a dbt manifest.json and return only its model nodes."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    nodes = data.get("nodes", {})
    return {uid: n for uid, n in nodes.items() if n.get("resource_type") == "model"}


def short_name(uid: str) -> str:
    """model.project.stg_orders -> stg_orders"""
    return uid.split(".")[-1]


def _sql_of(node: dict) -> str:
    """Prefer compiled SQL; fall back to raw."""
    return node.get("compiled_code") or node.get("raw_code") or ""


# --------------------------------------------------------------------------- #
# Diff: what changed between base and head
# --------------------------------------------------------------------------- #
def diff_models(base: dict, head: dict) -> dict[str, dict]:
    """
    Return {uid: {"kind": added|modified|deleted,
                  "removed_columns": [...], "added_columns": [...]}}
    """
    changes: dict[str, dict] = {}
    for uid, h in head.items():
        b = base.get(uid)
        if b is None:
            changes[uid] = {"kind": "added", "removed_columns": [], "added_columns": list(h.get("columns", {}))}
            continue
        sql_changed = _sql_of(b) != _sql_of(h)
        cols_b, cols_h = set(b.get("columns", {})), set(h.get("columns", {}))
        if sql_changed or cols_b != cols_h:
            changes[uid] = {
                "kind": "modified",
                "removed_columns": sorted(cols_b - cols_h),
                "added_columns": sorted(cols_h - cols_b),
            }
    for uid, b in base.items():
        if uid not in head:
            changes[uid] = {"kind": "deleted", "removed_columns": sorted(b.get("columns", {})), "added_columns": []}
    return changes


# --------------------------------------------------------------------------- #
# Dependency graph (forward = downstream)
# --------------------------------------------------------------------------- #
def downstream_map(nodes: dict) -> dict[str, set]:
    children: dict[str, set] = defaultdict(set)
    for uid, n in nodes.items():
        for parent in n.get("depends_on", {}).get("nodes", []):
            children[parent].add(uid)
    return children


def all_downstream(start: str, children: dict[str, set]) -> set:
    seen, stack = set(), [start]
    while stack:
        cur = stack.pop()
        for child in children.get(cur, ()):
            if child not in seen:
                seen.add(child)
                stack.append(child)
    return seen


# --------------------------------------------------------------------------- #
# Static column analysis (the interesting part)
# --------------------------------------------------------------------------- #
from functools import lru_cache


@lru_cache(maxsize=20000)
def _analyze(sql: str, dialect: str = "postgres") -> tuple:
    """
    Parse a SQL statement ONCE and return (referenced_columns, star_table_names).
    Cached so each model's SQL is parsed at most once across the whole run.
    Returns frozensets so the result is hashable/cacheable.
    """
    try:
        tree = sqlglot.parse_one(sql, dialect=dialect)
    except Exception:
        return frozenset(), frozenset()
    cols = frozenset(c.name for c in tree.find_all(exp.Column) if c.name)
    star_tables = frozenset()
    if any(True for _ in tree.find_all(exp.Star)):
        star_tables = frozenset(t.name for t in tree.find_all(exp.Table))
    return cols, star_tables


def _referenced_columns(sql: str, dialect: str = "postgres") -> frozenset:
    return _analyze(sql, dialect)[0]


def _selects_star_from(sql: str, parent_name: str, dialect: str = "postgres") -> bool:
    return parent_name in _analyze(sql, dialect)[1]


def assess(base: dict, head: dict, dialect: str = "postgres") -> dict:
    """
    Run the full analysis. Returns a structured result:
    {
      "changes": {...},
      "impacts": [ {model, kind, removed_columns, added_columns,
                    downstream: [ {model, severity, reason} ]} ],
      "breaking_count": int,
    }
    """
    changes = diff_models(base, head)
    children = downstream_map(head or base)
    impacts = []
    breaking = 0

    for uid, ch in changes.items():
        parent = short_name(uid)
        removed = ch["removed_columns"]
        downstream = []
        removed_set = set(removed)
        for d_uid in sorted(all_downstream(uid, children)):
            d_node = head.get(d_uid, {})
            d_sql = _sql_of(d_node)
            severity, reason = "info", "depends on the changed model"

            hits = removed_set & _referenced_columns(d_sql, dialect) if removed else set()
            if hits:
                severity = "breaking"
                reason = f"references removed column(s): {', '.join(sorted(hits))}"
            elif removed and _selects_star_from(d_sql, parent, dialect):
                severity = "warning"
                reason = "uses SELECT * from the changed model; output schema will change"

            if severity == "breaking":
                breaking += 1
            downstream.append({"model": short_name(d_uid), "severity": severity, "reason": reason})

        impacts.append({
            "model": parent,
            "kind": ch["kind"],
            "removed_columns": removed,
            "added_columns": ch["added_columns"],
            "downstream": downstream,
        })

    return {"changes": changes, "impacts": impacts, "breaking_count": breaking}
