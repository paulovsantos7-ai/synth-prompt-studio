#!/usr/bin/env python3
"""Shadow audit store para synth-prompt (stdlib: SQLite WAL + FTS5 + cadeia SHA-256)."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GENESIS_HASH = "0" * 64

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS items (
    source TEXT NOT NULL CHECK (source IN ('registry', 'library', 'user')),
    id TEXT NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    schema_version INTEGER NOT NULL DEFAULT 1,
    content_hash TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'deprecated')),
    updated_at TEXT NOT NULL,
    PRIMARY KEY (source, id)
);

CREATE INDEX IF NOT EXISTS idx_items_source_kind_status ON items(source, kind, status);

CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
    id UNINDEXED,
    source UNINDEXED,
    kind,
    title,
    body,
    content='items',
    content_rowid='rowid',
    tokenize='unicode61 remove_diacritics 2'
);

CREATE TRIGGER IF NOT EXISTS items_ai AFTER INSERT ON items BEGIN
    INSERT INTO items_fts(rowid, id, source, kind, title, body)
    VALUES (new.rowid, new.id, new.source, new.kind, new.title, new.body);
END;

CREATE TRIGGER IF NOT EXISTS items_ad AFTER DELETE ON items BEGIN
    INSERT INTO items_fts(items_fts, rowid, id, source, kind, title, body)
    VALUES ('delete', old.rowid, old.id, old.source, old.kind, old.title, old.body);
END;

CREATE TRIGGER IF NOT EXISTS items_au AFTER UPDATE ON items BEGIN
    INSERT INTO items_fts(items_fts, rowid, id, source, kind, title, body)
    VALUES ('delete', old.rowid, old.id, old.source, old.kind, old.title, old.body);
    INSERT INTO items_fts(rowid, id, source, kind, title, body)
    VALUES (new.rowid, new.id, new.source, new.kind, new.title, new.body);
END;

CREATE TABLE IF NOT EXISTS audit_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    timestamp_utc TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('IMPORT', 'CREATE', 'UPDATE', 'DEPRECATE', 'RESTORE')),
    source TEXT NOT NULL,
    item_id TEXT NOT NULL,
    prev_item_hash TEXT,
    new_item_hash TEXT NOT NULL,
    prev_event_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL,
    diff_payload TEXT NOT NULL,
    reason TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_events BEGIN
    SELECT RAISE(ABORT, 'audit_events is append-only');
END;

CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_events BEGIN
    SELECT RAISE(ABORT, 'audit_events is append-only');
END;
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def open_db(db_path: str | Path) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.executescript(SCHEMA_SQL)
    return conn


def _flatten_strings(value: Any, out: list[str]) -> None:
    if isinstance(value, (str, int, float)):
        out.append(str(value))
    elif isinstance(value, list):
        for elem in value:
            _flatten_strings(elem, out)
    elif isinstance(value, dict):
        for v in value.values():
            _flatten_strings(v, out)


def _guess_title_and_body(record: Any, fallback_id: str) -> tuple[str, str]:
    if isinstance(record, dict):
        title = str(
            record.get("title")
            or record.get("name")
            or record.get("label")
            or record.get("nome")
            or fallback_id
        )
        parts: list[str] = []
        _flatten_strings(record, parts)
        return title, " ".join(parts)
    return fallback_id, str(record)


def _append_audit(
    conn: sqlite3.Connection,
    actor: str,
    action: str,
    source: str,
    item_id: str,
    prev_item_hash: str | None,
    new_item_hash: str,
    diff_payload: dict[str, Any],
    reason: str,
) -> str:
    row = conn.execute("SELECT event_hash FROM audit_events ORDER BY seq DESC LIMIT 1").fetchone()
    prev_event_hash = row["event_hash"] if row else GENESIS_HASH
    event_id = str(uuid.uuid4())
    ts = utc_now()
    diff_canon = canonical_json(diff_payload)
    material = canonical_json([
        event_id,
        ts,
        actor,
        action,
        source,
        item_id,
        prev_item_hash or "",
        new_item_hash,
        prev_event_hash,
        diff_canon,
        reason,
    ])
    event_hash = sha256_text(material)
    conn.execute(
        """INSERT INTO audit_events
           (event_id, timestamp_utc, actor, action, source, item_id,
            prev_item_hash, new_item_hash, prev_event_hash, event_hash, diff_payload, reason)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            event_id,
            ts,
            actor,
            action,
            source,
            item_id,
            prev_item_hash,
            new_item_hash,
            prev_event_hash,
            event_hash,
            diff_canon,
            reason,
        ),
    )
    return event_hash


def _derive_preset_id(entry: dict[str, Any], seen: dict[str, int]) -> str:
    raw_id = entry.get("id")
    if raw_id:
        base = str(raw_id)
    else:
        identity = {"name": str(entry.get("name", "")), "seed": str(entry.get("seed", ""))}
        base = f"preset:{sha256_text(canonical_json(identity))[:16]}"
    count = seen.get(base, 0) + 1
    seen[base] = count
    return base if count == 1 else f"{base}#{count}"


def sync_library_snapshot(
    conn: sqlite3.Connection,
    entries: list[dict[str, Any]],
    source: str = "library",
    actor: str = "ui",
    reason: str = "snapshot sync",
    kind: str = "presets",
) -> dict[str, int]:
    """Sincroniza lista completa de presets sem apagar histórico (usa DEPRECATE/RESTORE)."""
    stats = {"created": 0, "updated": 0, "deprecated": 0, "restored": 0, "unchanged": 0}
    seen_counts: dict[str, int] = {}
    seen_ids: set[str] = set()
    now = utc_now()

    with conn:
        for entry in entries:
            item_id = _derive_preset_id(entry, seen_counts)
            seen_ids.add(item_id)
            raw_canon = canonical_json(entry)
            new_hash = sha256_text(raw_canon)
            title, body = _guess_title_and_body(entry, item_id)

            existing = conn.execute(
                "SELECT raw_json, content_hash, status FROM items WHERE source = ? AND id = ?",
                (source, item_id),
            ).fetchone()

            if existing is None:
                conn.execute(
                    """INSERT INTO items
                       (source, id, kind, title, body, raw_json, schema_version, content_hash, status, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, 1, ?, 'active', ?)""",
                    (source, item_id, kind, title, body, raw_canon, new_hash, now),
                )
                _append_audit(
                    conn, actor, "CREATE", source, item_id, None, new_hash,
                    {"before": None, "after": entry}, reason,
                )
                stats["created"] += 1
            elif existing["status"] == "deprecated":
                conn.execute(
                    """UPDATE items
                       SET kind=?, title=?, body=?, raw_json=?, content_hash=?, status='active', updated_at=?
                       WHERE source=? AND id=?""",
                    (kind, title, body, raw_canon, new_hash, now, source, item_id),
                )
                _append_audit(
                    conn, actor, "RESTORE", source, item_id, existing["content_hash"], new_hash,
                    {
                        "status": {"before": "deprecated", "after": "active"},
                        "before": json.loads(existing["raw_json"]),
                        "after": entry,
                    },
                    reason,
                )
                stats["restored"] += 1
            elif existing["content_hash"] != new_hash:
                conn.execute(
                    """UPDATE items
                       SET kind=?, title=?, body=?, raw_json=?, content_hash=?, updated_at=?
                       WHERE source=? AND id=?""",
                    (kind, title, body, raw_canon, new_hash, now, source, item_id),
                )
                _append_audit(
                    conn, actor, "UPDATE", source, item_id, existing["content_hash"], new_hash,
                    {"before": json.loads(existing["raw_json"]), "after": entry}, reason,
                )
                stats["updated"] += 1
            else:
                stats["unchanged"] += 1

        active_rows = conn.execute(
            "SELECT id, content_hash FROM items WHERE source = ? AND status = 'active'",
            (source,),
        ).fetchall()
        for row in active_rows:
            if row["id"] in seen_ids:
                continue
            conn.execute(
                "UPDATE items SET status='deprecated', updated_at=? WHERE source=? AND id=?",
                (now, source, row["id"]),
            )
            _append_audit(
                conn, actor, "DEPRECATE", source, row["id"], row["content_hash"], row["content_hash"],
                {"status": {"before": "active", "after": "deprecated"}}, reason,
            )
            stats["deprecated"] += 1

    return stats


def sync_registry_file(
    conn: sqlite3.Connection,
    registry_path: str | Path,
    actor: str = "cli",
) -> dict[str, int]:
    """Importa/atualiza seções de registry.json isoladas em source='registry'."""
    path = Path(registry_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    stats = {"imported": 0, "skipped": 0}
    now = utc_now()

    if not isinstance(data, dict):
        raise ValueError("registry.json deve ser um objeto JSON no nível raiz.")

    with conn:
        for key, value in data.items():
            records: list[tuple[str, Any]] = []
            if isinstance(value, list):
                for idx, elem in enumerate(value):
                    if isinstance(elem, dict) and elem.get("id"):
                        rid = f"{key}:{elem['id']}"
                    else:
                        rid = f"{key}:{idx:04d}"
                    records.append((rid, elem))
            elif isinstance(value, dict):
                for subk, subv in value.items():
                    records.append((f"{key}:{subk}", subv))
            else:
                records.append((key, {"value": value}))

            for rid, payload in records:
                raw_canon = canonical_json(payload)
                new_hash = sha256_text(raw_canon)
                title, body = _guess_title_and_body(payload, rid)
                existing = conn.execute(
                    "SELECT content_hash FROM items WHERE source = 'registry' AND id = ?",
                    (rid,),
                ).fetchone()
                if existing and existing["content_hash"] == new_hash:
                    stats["skipped"] += 1
                    continue
                prev_hash = existing["content_hash"] if existing else None
                conn.execute(
                    """INSERT INTO items
                       (source, id, kind, title, body, raw_json, schema_version, content_hash, status, updated_at)
                       VALUES ('registry', ?, ?, ?, ?, ?, 1, ?, 'active', ?)
                       ON CONFLICT(source, id) DO UPDATE SET
                           kind=excluded.kind,
                           title=excluded.title,
                           body=excluded.body,
                           raw_json=excluded.raw_json,
                           content_hash=excluded.content_hash,
                           status='active',
                           updated_at=excluded.updated_at""",
                    (rid, key, title, body, raw_canon, new_hash, now),
                )
                _append_audit(
                    conn, actor, "IMPORT", "registry", rid, prev_hash, new_hash,
                    {"kind": key, "file": str(path)}, "sync registry.json",
                )
                stats["imported"] += 1

    return stats


def search_fts(
    conn: sqlite3.Connection,
    query: str,
    source: str | None = None,
    kind: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    tokens = [t.replace('"', "").replace("*", "").strip() for t in query.split()]
    tokens = [t for t in tokens if t]
    if not tokens:
        return []
    fts_expr = " ".join(f'"{t}"*' for t in tokens)

    clauses = ["items_fts MATCH ?", "i.status = 'active'"]
    params: list[Any] = [fts_expr]
    if source:
        clauses.append("i.source = ?")
        params.append(source)
    if kind:
        clauses.append("i.kind = ?")
        params.append(kind)
    params.append(limit)

    sql = f"""
        SELECT i.source, i.id, i.kind, i.title, i.status, bm25(items_fts) AS rank
        FROM items_fts
        JOIN items i ON i.rowid = items_fts.rowid
        WHERE {' AND '.join(clauses)}
        ORDER BY rank
        LIMIT ?
    """
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def export_library_json(conn: sqlite3.Connection, out_path: str | Path, source: str = "library") -> int:
    rows = conn.execute(
        "SELECT raw_json FROM items WHERE source = ? AND status = 'active' ORDER BY rowid ASC",
        (source,),
    ).fetchall()
    output = [json.loads(r["raw_json"]) for r in rows]

    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_export_", dir=str(dest.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, dest)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
    return len(output)


def verify_integrity(conn: sqlite3.Connection) -> dict[str, Any]:
    errors: list[str] = []
    ic = conn.execute("PRAGMA integrity_check;").fetchone()[0]
    if ic != "ok":
        errors.append(f"SQLite integrity_check falhou: {ic}")

    for r in conn.execute("SELECT source, id, raw_json, content_hash FROM items").fetchall():
        if r["content_hash"] != sha256_text(r["raw_json"]):
            errors.append(f"Hash divergente em {r['source']}:{r['id']}")

    prev = GENESIS_HASH
    count = 0
    for r in conn.execute("SELECT * FROM audit_events ORDER BY seq ASC").fetchall():
        count += 1
        if r["prev_event_hash"] != prev:
            errors.append(f"Cadeia rompida em seq={r['seq']} (event_id={r['event_id']})")
        material = canonical_json([
            r["event_id"],
            r["timestamp_utc"],
            r["actor"],
            r["action"],
            r["source"],
            r["item_id"],
            r["prev_item_hash"] or "",
            r["new_item_hash"],
            r["prev_event_hash"],
            r["diff_payload"],
            r["reason"],
        ])
        if r["event_hash"] != sha256_text(material):
            errors.append(f"event_hash inválido em seq={r['seq']}")
        prev = r["event_hash"]

    try:
        conn.execute("INSERT INTO items_fts(items_fts) VALUES('integrity-check')")
    except sqlite3.DatabaseError as exc:
        errors.append(f"FTS5 integrity-check falhou: {exc}")

    return {"ok": not errors, "audit_events": count, "errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser(description="synth-prompt audit store (SQLite WAL + FTS5)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_lib = sub.add_parser("sync-library")
    p_lib.add_argument("--db", required=True)
    p_lib.add_argument("--json", required=True)

    p_reg = sub.add_parser("sync-registry")
    p_reg.add_argument("--db", required=True)
    p_reg.add_argument("--json", required=True)

    p_srch = sub.add_parser("search")
    p_srch.add_argument("--db", required=True)
    p_srch.add_argument("--query", required=True)
    p_srch.add_argument("--source", choices=("registry", "library", "user"))
    p_srch.add_argument("--kind")
    p_srch.add_argument("--limit", type=int, default=20)

    p_exp = sub.add_parser("export")
    p_exp.add_argument("--db", required=True)
    p_exp.add_argument("--out", required=True)
    p_exp.add_argument("--source", choices=("registry", "library", "user"), default="library")

    p_ver = sub.add_parser("verify")
    p_ver.add_argument("--db", required=True)

    args = parser.parse_args()
    conn = open_db(args.db)
    try:
        if args.cmd == "sync-library":
            entries = json.loads(Path(args.json).read_text(encoding="utf-8"))
            if not isinstance(entries, list):
                raise ValueError("library.json deve ser uma lista JSON.")
            print(json.dumps(sync_library_snapshot(conn, entries, actor="cli"), ensure_ascii=False))
        elif args.cmd == "sync-registry":
            print(json.dumps(sync_registry_file(conn, args.json, actor="cli"), ensure_ascii=False))
        elif args.cmd == "search":
            rows = search_fts(conn, args.query, source=args.source, kind=args.kind, limit=args.limit)
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        elif args.cmd == "export":
            n = export_library_json(conn, args.out, source=args.source)
            print(json.dumps({"exported": n, "out": args.out}, ensure_ascii=False))
        elif args.cmd == "verify":
            res = verify_integrity(conn)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0 if res["ok"] else 1
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
