# -*- coding: utf-8 -*-
r"""mem_index.py — сквозной полнотекстовый индекс рабочей папки (SQLite FTS5).

Что индексирует: все *.md рабочей папки — библиотеку (папка "Библиотека") и документы
проектов (docs проекта, AGENTS.md, README.md и т.п.).
Код (.lsp/.py/.ps1) не индексируется: для проекта есть свой индекс
`<Проект>\tools\mem.cmd`, а здесь задача — «найти, где это написано словами».

Зависимостей нет: только stdlib (sqlite3).

Команды:
    py -3 tools/mem_index.py build                 # полная пересборка
    py -3 tools/mem_index.py update                # догон по mtime/size
    py -3 tools/mem_index.py status                # что в индексе
    py -3 tools/mem_index.py search "запрос" [--project LCM] [--topic геодезия]
                                           [--corpus vault|repo|root] [--limit 8] [--json]
                                           [--no-update]

search перед поиском сам догоняет изменения по mtime/size (как проектный индекс);
--no-update отключает догон и ищет по последней сборке.

База: `.memory\\workspace.db` в корне рабочей папки (каталог скрытый, не коммитится).
Если запись недоступна, search/status открывают базу только для чтения.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_DIR = Path(os.environ.get("MEM_DB_DIR") or (ROOT / ".memory"))
DB_PATH = DB_DIR / "workspace.db"

SKIP_DIRS = {".git", "_tmp", "node_modules", "__pycache__", ".obsidian",
             ".memory", ".venv", "venv", ".pytest_cache", ".idea", ".vscode",
             "memory-kit"}
VAULT_DIR = "Библиотека"

SCHEMA_VERSION = "2"   # 2: колонка code — код проекта из карточки (LCM), не только папка

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS files (
    path TEXT PRIMARY KEY, mtime REAL, size INTEGER,
    project TEXT, code TEXT, topic TEXT, kind TEXT, corpus TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS notes USING fts5(
    title, headings, tags, body,
    path UNINDEXED, project UNINDEXED, code UNINDEXED, topic UNINDEXED,
    kind UNINDEXED, corpus UNINDEXED,
    tokenize = 'unicode61 remove_diacritics 2');
"""


def norm(text: str) -> str:
    return re.sub(r"[ёЁ]", "е", text.lower())


def read_text(path: Path) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            return path.read_text(encoding=enc)
        except (UnicodeDecodeError, OSError):
            continue
    return ""


def parse_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    head, body = text[3:end], text[end + 4:]
    data: dict[str, str] = {}
    for line in head.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data, body.lstrip("\n")


def headings_of(body: str) -> list[str]:
    return [m.group(2).strip() for m in re.finditer(r"^(#{1,6})\s+(.+)$", body, re.M)]


def corpus_of(rel: Path) -> tuple[str, str]:
    parts = rel.parts
    project = ""
    if parts:
        candidate = ROOT / parts[0]
        if (candidate / ".git").exists():
            project = parts[0]
    if parts and parts[0] == VAULT_DIR:
        return project, "vault"
    return project, ("repo" if project else "root")


def collect() -> list[Path]:
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if name.lower().endswith(".md"):
                found.append(Path(dirpath) / name)
    return found


def schema_ok(conn: sqlite3.Connection) -> bool:
    try:
        row = conn.execute("SELECT value FROM meta WHERE key='schema'").fetchone()
    except sqlite3.Error:
        return False
    return bool(row and row[0] == SCHEMA_VERSION)


def connect(write: bool) -> sqlite3.Connection:
    if write:
        DB_DIR.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
        conn.executescript(SCHEMA)
        if not schema_ok(conn):
            # старая база: таблицы не пересоздадутся сами (IF NOT EXISTS)
            conn.execute("DROP TABLE IF EXISTS notes")
            conn.execute("DROP TABLE IF EXISTS files")
            conn.executescript(SCHEMA)
        conn.execute("INSERT OR REPLACE INTO meta VALUES ('schema', ?)", (SCHEMA_VERSION,))
        return conn
    uri = f"file:{DB_PATH.as_posix()}?mode=ro"
    if not DB_PATH.exists():
        raise SystemExit(f"индекса нет: {DB_PATH}\n  постройте его: py -3 tools/mem_index.py build")
    return sqlite3.connect(uri, uri=True)


_PROJECT_CODES: dict[str, str] | None = None


def project_codes() -> dict[str, str]:
    """Код проекта из его карточки в библиотеке: LayerCycleManager → LCM.

    Папка проекта — надёжный якорь (у документов репозитория нет frontmatter),
    а код `project: LCM` пишется только в карточке. Поэтому фильтр `--project`
    должен понимать оба имени, а не только имя папки.
    """
    global _PROJECT_CODES
    if _PROJECT_CODES is not None:
        return _PROJECT_CODES
    codes: dict[str, str] = {}
    base = ROOT / VAULT_DIR / "Проекты"
    if base.is_dir():
        for card in base.glob("*/00 Карточка*.md"):
            fm, _unused = parse_frontmatter(read_text(card))
            code = fm.get("project", "").strip()
            if code:
                codes[card.parent.name] = code
    _PROJECT_CODES = codes
    return codes


def index_one(conn: sqlite3.Connection, path: Path) -> None:
    text = read_text(path)
    rel = path.relative_to(ROOT)
    fm, body = parse_frontmatter(text)
    title = fm.get("title") or path.stem
    heads = headings_of(body)
    tags = fm.get("tags", "")
    project, corpus = corpus_of(rel)
    topic = fm.get("topic", "")
    kind = fm.get("type", "")
    code = fm.get("project", "").strip() or project_codes().get(project, "")
    conn.execute("INSERT OR REPLACE INTO notes "
                 "(title, headings, tags, body, path, project, code, topic, kind, corpus) "
                 "VALUES (?,?,?,?,?,?,?,?,?,?)",
                 (title, " | ".join(heads), tags, norm(body),
                  str(rel).replace("\\", "/"), project, code, topic, kind, corpus))
    stat = path.stat()
    conn.execute("INSERT OR REPLACE INTO files "
                 "(path, mtime, size, project, code, topic, kind, corpus) "
                 "VALUES (?,?,?,?,?,?,?,?)",
                 (str(rel).replace("\\", "/"), stat.st_mtime, stat.st_size,
                  project, code, topic, kind, corpus))


def build() -> None:
    global _PROJECT_CODES
    _PROJECT_CODES = None
    conn = connect(True)
    conn.execute("DELETE FROM notes")
    conn.execute("DELETE FROM files")
    files = collect()
    for path in files:
        index_one(conn, path)
    conn.execute("INSERT OR REPLACE INTO meta VALUES ('last_build', datetime('now','localtime'))")
    conn.commit()
    conn.close()
    print(f"проиндексировано файлов: {len(files)}")
    print(f"база: {DB_PATH}")


def update(quiet: bool = False) -> None:
    global _PROJECT_CODES
    _PROJECT_CODES = None
    conn = connect(True)
    known = {row[0]: (row[1], row[2]) for row in conn.execute("SELECT path, mtime, size FROM files")}
    changed = removed = 0
    seen = set()
    for path in collect():
        rel = str(path.relative_to(ROOT)).replace("\\", "/")
        seen.add(rel)
        stat = path.stat()
        if known.get(rel) != (stat.st_mtime, stat.st_size):
            conn.execute("DELETE FROM files WHERE path = ?", (rel,))
            conn.execute("DELETE FROM notes WHERE path = ?", (rel,))
            index_one(conn, path)
            changed += 1
    for rel in set(known) - seen:
        conn.execute("DELETE FROM files WHERE path = ?", (rel,))
        conn.execute("DELETE FROM notes WHERE path = ?", (rel,))
        removed += 1
    conn.execute("INSERT OR REPLACE INTO meta VALUES ('last_build', datetime('now','localtime'))")
    conn.commit()
    conn.close()
    if not quiet:
        print(f"обновлено: {changed}, удалено: {removed}")


def status() -> None:
    conn = connect(False)
    total = conn.execute("SELECT count(*) FROM files").fetchone()[0]
    last = conn.execute("SELECT value FROM meta WHERE key='last_build'").fetchone()
    print(f"файлов в индексе: {total}")
    print(f"база: {DB_PATH} ({DB_PATH.stat().st_size // 1024} КБ)")
    print(f"последняя пересборка: {last[0] if last else '—'}")
    for corpus, count in conn.execute("SELECT corpus, count(*) FROM files GROUP BY corpus"):
        print(f"  {corpus}: {count}")
    for project, count in conn.execute(
            "SELECT project, count(*) FROM files WHERE project != '' GROUP BY project"):
        code = project_codes().get(project, "")
        print(f"  проект {project}{f' ({code})' if code else ''}: {count}")
    conn.close()


def locate(rel: str, tokens: list[str]) -> tuple[int, str]:
    text = read_text(ROOT / rel)
    if not text:
        return 0, ""
    heading = ""
    for i, line in enumerate(text.splitlines(), 1):
        if line.startswith("#"):
            heading = line.lstrip("#").strip()
        if any(t in norm(line) for t in tokens):
            return i, heading
    return 0, ""


def search(query: str, project: str, topic: str, corpus: str, limit: int, as_json: bool,
           no_update: bool = False) -> None:
    if not DB_PATH.exists():
        build()
    elif not no_update:
        try:
            update(quiet=True)
        except (OSError, sqlite3.Error) as exc:
            print(f"индекс не обновлён: {exc}", file=sys.stderr)
    conn = connect(False)
    if not schema_ok(conn):
        conn.close()
        build()
        conn = connect(False)
    tokens = [norm(t) for t in re.findall(r"\w+", query) if len(t) > 1]
    if not tokens:
        raise SystemExit("пустой запрос")
    fts = " ".join(tokens)
    sql = ("SELECT path, project, code, topic, corpus, title, "
           "bm25(notes, 10, 4, 6, 1) AS score FROM notes WHERE notes MATCH ?")
    params: list = [fts]
    if project:
        sql += " AND (project = ? OR code = ?)"
        params += [project, project]
    if topic:
        sql += " AND topic = ?"
        params.append(topic)
    if corpus:
        sql += " AND corpus = ?"
        params.append(corpus)
    sql += " ORDER BY score LIMIT ?"
    rows = conn.execute(sql, params + [limit]).fetchall()
    if not rows and len(tokens) > 1:
        rows = conn.execute(sql, [" OR ".join(tokens)] + params[1:] + [limit]).fetchall()
    conn.close()
    out = []
    for path, proj, code, top, corp, title, score in rows:
        line, heading = locate(path, tokens)
        out.append({"path": path, "project": proj, "code": code, "topic": top or "",
                    "corpus": corp, "line": line, "section": heading,
                    "score": round(score, 3)})
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return
    if not out:
        print("ничего не найдено")
        return
    for item in out:
        bits = [item["path"] + (f":{item['line']}" if item["line"] else "")]
        if item["section"]:
            bits.append(f"[{item['section']}]")
        meta = item["code"] or item["project"] or item["topic"] or item["corpus"]
        print(" ".join(bits) + f"  ({meta})")


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    parser = argparse.ArgumentParser(prog="mem", description="индекс рабочей папки (FTS5)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    sub.add_parser("update")
    sub.add_parser("status")
    p = sub.add_parser("search")
    p.add_argument("query")
    p.add_argument("--project", default="")
    p.add_argument("--topic", default="")
    p.add_argument("--corpus", default="", choices=["", "vault", "repo", "root"])
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--json", action="store_true")
    p.add_argument("--no-update", action="store_true")
    args = parser.parse_args()
    if args.cmd == "build":
        build()
    elif args.cmd == "update":
        update()
    elif args.cmd == "status":
        status()
    else:
        search(args.query, args.project, args.topic, args.corpus, args.limit, args.json,
               args.no_update)


if __name__ == "__main__":
    main()
