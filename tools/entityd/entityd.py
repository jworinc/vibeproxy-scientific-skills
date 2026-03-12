#!/usr/bin/env python3
"""entityd — localhost-only entity daemon for OpenClaw workspace data.

v1 API (HTTP JSON):
- GET  /v1/health                (public)
- GET  /v1/tasks                 (auth)
- GET  /v1/tasks/<K###>          (auth)
- PATCH /v1/tasks/<K###>         (auth; legacy/ambiguous; status only)
- PATCH /v1/tasks/by-rel-path    (auth; unambiguous; patch frontmatter fields)
- GET  /v1/threads               (auth; read-only)
- GET  /v1/projects              (auth; read-only)

Auth:
- X-Entityd-Token (preferred)
- X-Clawboard-Token (legacy compatibility)

Workspace SSOT:
- Tasks:   <workspace>/projects/*/tasks/K*.md
- Threads: <workspace>/threads/T*.md

Dependencies:
- PyYAML (yaml) for safe frontmatter read/write.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import fcntl
import hashlib
import http.server
import json
import os
import re
import shutil
import socketserver
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

DEFAULT_PORT = 3210

DEFAULT_STATE_DIR = os.path.expanduser("~/.openclaw/entityd")
DEFAULT_CONFIG_PATH = os.path.expanduser("~/.openclaw/entityd/config.json")

TOKEN_HEADER = "X-Entityd-Token"
LEGACY_TOKEN_HEADER = "X-Clawboard-Token"

STATUS_VALUES = {"inbox", "next", "waiting", "later", "done"}

# Dry-run mode: when enabled, PATCH endpoints validate and compute the planned
# change but do NOT write to disk or create backups.
# Controlled by env var ENTITYD_DRY_RUN (truthy: 1,true,yes,on).
DRY_RUN_ENV = "ENTITYD_DRY_RUN"

TASK_FILE_RE = re.compile(r"^(K\d{3}).*\.md$", re.IGNORECASE)
THREAD_FILE_RE = re.compile(r"^(T\d{3}).*\.md$", re.IGNORECASE)

FRONTMATTER_RE = re.compile(r"^---\n([\s\S]*?)\n---", re.MULTILINE)
TASK_WIKILINK_RE = re.compile(r"\[\[\s*(K\d{3})\s*(?:\|[^\]]+)?\]\]", re.IGNORECASE)


def _utc_now_compact() -> str:
    return _dt.datetime.utcnow().strftime("%Y%m%d-%H%M%S")


def _json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _is_truthy_env(name: str) -> bool:
    v = (os.environ.get(name) or "").strip().lower()
    return v in {"1", "true", "yes", "on"}


def _read_json_file(path: Path) -> Dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def _sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _safe_realpath(p: Path) -> Path:
    return Path(os.path.realpath(str(p)))


def _is_under(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except Exception:
        return False


@dataclass
class Config:
    workspace_root: Path
    token_sha256: str
    port: int = DEFAULT_PORT
    backups_dir: Path = Path(DEFAULT_STATE_DIR) / "backups"
    lock_file: Path = Path(DEFAULT_STATE_DIR) / "lock"

    @staticmethod
    def load(path: Path) -> "Config":
        raw = _read_json_file(path)

        workspace_root = raw.get("workspace_root")
        if not workspace_root:
            raise ValueError("config missing workspace_root")

        token_sha256 = (raw.get("token_sha256") or "").strip()
        token_plain = (raw.get("token") or "").strip()
        if token_plain and not token_sha256:
            token_sha256 = _sha256_hex(token_plain)
        if not token_sha256:
            raise ValueError("config missing token_sha256 (or token)")

        port = int(raw.get("port") or DEFAULT_PORT)
        backups_dir = Path(
            os.path.expanduser(raw.get("backups_dir") or str(Path(DEFAULT_STATE_DIR) / "backups"))
        )
        lock_file = Path(os.path.expanduser(raw.get("lock_file") or str(Path(DEFAULT_STATE_DIR) / "lock")))

        return Config(
            workspace_root=_safe_realpath(Path(os.path.expanduser(workspace_root))),
            token_sha256=token_sha256,
            port=port,
            backups_dir=backups_dir,
            lock_file=lock_file,
        )


class FileLock:
    def __init__(self, lock_path: Path):
        self.lock_path = lock_path
        self._fd = None

    def __enter__(self):
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._fd = open(self.lock_path, "a+")
        fcntl.flock(self._fd.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if self._fd:
                fcntl.flock(self._fd.fileno(), fcntl.LOCK_UN)
        finally:
            try:
                if self._fd:
                    self._fd.close()
            finally:
                self._fd = None


def _atomic_write_bytes(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("wb", dir=str(dest.parent), delete=False) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
        tmp_path = Path(tmp.name)
    os.replace(str(tmp_path), str(dest))


def _backup_file(src: Path, backups_dir: Path, rel_tag: str) -> Path:
    backups_dir.mkdir(parents=True, exist_ok=True)
    ts = _utc_now_compact()
    safe_tag = re.sub(r"[^A-Za-z0-9._-]+", "_", rel_tag)[:120]
    backup_name = f"{ts}__{safe_tag}.bak"
    dest = backups_dir / backup_name
    shutil.copy2(src, dest)
    return dest


def _extract_frontmatter(content: str) -> Tuple[Optional[str], str, str]:
    m = FRONTMATTER_RE.search(content)
    if not m:
        return None, "", content
    fm = m.group(1)
    before = content[: m.start(0)]
    after = content[m.end(0) :]
    return fm, before, after


def _parse_frontmatter_lines(fm: str) -> List[str]:
    return fm.split("\n")


def _get_frontmatter_key(lines: List[str], key: str) -> Optional[Tuple[int, str]]:
    prefix = key + ":"
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.lower().startswith(prefix.lower()):
            val = stripped[len(prefix) :].strip()
            return i, val
    return None


def _set_frontmatter_key(lines: List[str], key: str, value: str) -> List[str]:
    found = _get_frontmatter_key(lines, key)
    if found:
        idx, _old = found
        indent = re.match(r"^\s*", lines[idx]).group(0)
        lines[idx] = f"{indent}{key}: {value}"
        return lines
    lines.append(f"{key}: {value}")
    return lines


def _render_frontmatter(lines: List[str]) -> str:
    return "\n".join(lines).rstrip("\n")


def _render_frontmatter_yaml(fm: Dict[str, Any]) -> str:
    # Keep output stable-ish: block style, preserve unicode.
    # sort_keys keeps deterministic output for diffs.
    s = yaml.safe_dump(
        fm,
        sort_keys=True,
        allow_unicode=True,
        default_flow_style=False,
        width=120,
    )
    return s.rstrip("\n")


@dataclass
class Task:
    id: str
    project: Optional[str]
    title: str
    status: str
    created: Optional[str]
    due: Optional[str]
    tags: List[str]
    context: Optional[str]
    energy: Optional[str]
    rel_path: str
    threads: List[str]


def _normalize_status(raw: str) -> str:
    s = (raw or "").strip().lower()
    return s if s in STATUS_VALUES else "unknown"


def _strip_quotes(s: str) -> str:
    t = (s or "").strip()
    if (t.startswith('"') and t.endswith('"')) or (t.startswith("'") and t.endswith("'")):
        return t[1:-1]
    return t


def _parse_inline_array(raw: str) -> List[str]:
    t = (raw or "").strip()
    if not (t.startswith("[") and t.endswith("]")):
        return []
    inner = t[1:-1].strip()
    if not inner:
        return []
    out: List[str] = []
    for part in inner.split(","):
        v = _strip_quotes(part.strip())
        if v:
            out.append(v)
    return out


def _parse_frontmatter_light(fm: str) -> Dict[str, Any]:
    """Parse YAML frontmatter.

    We use safe_load to support richer values (e.g., proper YAML lists), but we
    keep our API contract constrained (strings/lists only for the fields we care about).

    Returns a dict; non-mapping YAML parses return {}.
    """
    try:
        data = yaml.safe_load(fm) if fm is not None else None
    except Exception:
        # Fallback to extremely-light parsing for resilience.
        out: Dict[str, Any] = {}
        for line in (fm or "").split("\n"):
            trimmed = line.strip()
            if not trimmed or trimmed.startswith("#"):
                continue
            if ":" not in trimmed:
                continue
            key, value_raw = trimmed.split(":", 1)
            key = key.strip()
            value_raw = value_raw.strip()
            if not key:
                continue
            if value_raw.startswith("[") and value_raw.endswith("]"):
                out[key] = _parse_inline_array(value_raw)
            else:
                out[key] = _strip_quotes(value_raw)
        return out

    return data if isinstance(data, dict) else {}


def _scan_task_files(workspace_root: Path) -> List[Tuple[str, Path]]:
    projects_dir = workspace_root / "projects"
    try:
        entries = [p for p in projects_dir.iterdir() if p.is_dir()]
    except FileNotFoundError:
        return []

    out: List[Tuple[str, Path]] = []
    for project_dir in entries:
        tasks_dir = project_dir / "tasks"
        if not tasks_dir.exists() or not tasks_dir.is_dir():
            continue
        for file in tasks_dir.iterdir():
            if not file.is_file():
                continue
            if not TASK_FILE_RE.match(file.name):
                continue
            rel = str(Path("projects") / project_dir.name / "tasks" / file.name)
            out.append((rel, file))
    return out


def _scan_thread_mentions(workspace_root: Path) -> Dict[str, List[str]]:
    threads_dir = workspace_root / "threads"
    mentions: Dict[str, set] = {}
    if not threads_dir.exists() or not threads_dir.is_dir():
        return {}

    for file in threads_dir.iterdir():
        if not file.is_file():
            continue
        m = THREAD_FILE_RE.match(file.name)
        if not m:
            continue
        thread_id = m.group(1).upper()
        try:
            content = file.read_text(encoding="utf-8")
        except Exception:
            continue
        for tm in TASK_WIKILINK_RE.finditer(content):
            task_id = (tm.group(1) or "").upper()
            if not task_id:
                continue
            mentions.setdefault(task_id, set()).add(thread_id)

    return {k: sorted(list(v)) for k, v in mentions.items()}


def _load_tasks(workspace_root: Path) -> Tuple[List[Task], List[str], List[str]]:
    task_files = _scan_task_files(workspace_root)
    mentions = _scan_thread_mentions(workspace_root)

    tasks: List[Task] = []
    projects: set = set()
    threads: set = set()

    for rel, abs_path in task_files:
        try:
            content = abs_path.read_text(encoding="utf-8")
        except Exception:
            continue

        fm_raw, _before, _after = _extract_frontmatter(content)
        fm = _parse_frontmatter_light(fm_raw or "") if fm_raw else {}

        file_id_match = TASK_FILE_RE.match(abs_path.name)
        file_id = (file_id_match.group(1) if file_id_match else "")
        tid = str(fm.get("id") or file_id or "").upper()
        if not tid:
            continue

        project = str(fm.get("project") or "").upper() or None
        title = str(fm.get("title") or tid)
        status = _normalize_status(str(fm.get("status") or ""))
        created = str(fm.get("created") or "") or None
        due = str(fm.get("due") or "") or None
        tags = fm.get("tags") if isinstance(fm.get("tags"), list) else []
        tags = [str(t) for t in tags]
        context = str(fm.get("context") or "") or None
        energy = str(fm.get("energy") or "") or None

        if project:
            projects.add(project)

        th = mentions.get(tid, [])
        for t in th:
            threads.add(t)

        tasks.append(
            Task(
                id=tid,
                project=project,
                title=title,
                status=status,
                created=created,
                due=due,
                tags=tags,
                context=context,
                energy=energy,
                rel_path=rel,
                threads=th,
            )
        )

    return tasks, sorted(list(projects)), sorted(list(threads))


def _resolve_task_path(workspace_root: Path, task_id: str) -> Optional[Tuple[str, Path]]:
    task_id = task_id.upper()
    for rel, abs_path in _scan_task_files(workspace_root):
        m = TASK_FILE_RE.match(abs_path.name)
        if not m:
            continue
        fid = m.group(1).upper()
        if fid == task_id:
            return rel, abs_path
    return None


def _constant_time_eq(a: str, b: str) -> bool:
    if not isinstance(a, str) or not isinstance(b, str):
        return False
    ba = a.encode("utf-8")
    bb = b.encode("utf-8")
    if len(ba) != len(bb):
        _ = hashlib.sha256(bytes(len(ba))).digest()
        return False
    res = 0
    for x, y in zip(ba, bb):
        res |= x ^ y
    return res == 0


class EntitydHandler(http.server.BaseHTTPRequestHandler):
    server_version = "entityd/1.0"

    def do_GET(self):
        try:
            self._handle_get()
        except Exception:
            self._json({"error": "internal_error"}, status=500)

    def do_PATCH(self):
        try:
            self._handle_patch()
        except Exception:
            self._json({"error": "internal_error"}, status=500)

    def log_message(self, fmt: str, *args):
        if getattr(self.server, "verbose", False):
            super().log_message(fmt, *args)

    def _require_auth(self) -> bool:
        # Public health endpoint.
        if self.path.startswith("/v1/health"):
            return True

        token = (self.headers.get(TOKEN_HEADER) or "").strip()
        if not token:
            token = (self.headers.get(LEGACY_TOKEN_HEADER) or "").strip()
        if not token:
            self._json({"error": "missing_token"}, status=401)
            return False

        token_hash = _sha256_hex(token)
        if not _constant_time_eq(token_hash, self.server.config.token_sha256):
            self._json({"error": "invalid_token"}, status=403)
            return False

        return True

    def _handle_get(self):
        if not self._require_auth():
            return

        path, _, qs = self.path.partition("?")

        if path == "/v1/health":
            return self._json(
                {
                    "ok": True,
                    "service": "entityd",
                    "version": "v1",
                    "dry_run": bool(getattr(self.server, "dry_run", False)),
                }
            )

        if path == "/v1/tasks":
            # Basic filtering via query: status, project, thread.
            params = _parse_query(qs)
            status = params.get("status")
            project = params.get("project")
            thread = params.get("thread")

            tasks, projects, threads = _load_tasks(self.server.config.workspace_root)

            def keep(t: Task) -> bool:
                if status and t.status != status:
                    return False
                if project and (t.project or "") != project:
                    return False
                if thread and thread not in (t.threads or []):
                    return False
                return True

            filtered = [t for t in tasks if keep(t)]
            return self._json(
                {
                    "tasks": [t.__dict__ for t in filtered],
                    "projects": projects,
                    "threads": threads,
                }
            )

        m = re.match(r"^/v1/tasks/(K\d{3})$", path, re.IGNORECASE)
        if m:
            task_id = m.group(1).upper()
            tasks, _projects, _threads = _load_tasks(self.server.config.workspace_root)
            for t in tasks:
                if t.id.upper() == task_id:
                    return self._json({"task": t.__dict__})
            return self._json({"error": "task_not_found"}, status=404)

        if path == "/v1/threads":
            threads_dir = self.server.config.workspace_root / "threads"
            items: List[Dict[str, Any]] = []
            mentions = _scan_thread_mentions(self.server.config.workspace_root)
            if threads_dir.exists() and threads_dir.is_dir():
                for file in threads_dir.iterdir():
                    if not file.is_file():
                        continue
                    mm = THREAD_FILE_RE.match(file.name)
                    if not mm:
                        continue
                    tid = mm.group(1).upper()
                    task_ids = sorted([k for k, v in mentions.items() if tid in v])
                    rel = str(Path("threads") / file.name)
                    items.append({"id": tid, "rel_path": rel, "tasks": task_ids})
            items.sort(key=lambda x: x["id"])
            return self._json({"threads": items})

        if path == "/v1/projects":
            _tasks, projects, _threads = _load_tasks(self.server.config.workspace_root)
            return self._json({"projects": projects})

        return self._json({"error": "not_found"}, status=404)

    def _handle_patch(self):
        if not self._require_auth():
            return

        path, _, _qs = self.path.partition("?")

        # Legacy endpoint (ambiguous across projects): PATCH /v1/tasks/K### {status}
        # Kept for compatibility with older Mission Control.
        m = re.match(r"^/v1/tasks/(K\d{3})$", path, re.IGNORECASE)
        if m:
            task_id = m.group(1).upper()
            body = self._read_json_body(max_bytes=64_000)
            if body is None:
                return

            status = body.get("status")
            if status is None:
                return self._json({"error": "missing_status"}, status=400)

            try:
                updated = self.server.update_task_status(task_id, str(status))
            except ValueError as e:
                msg = str(e)
                if msg == "invalid_status":
                    return self._json({"error": "invalid_status", "allowed": sorted(list(STATUS_VALUES))}, status=400)
                return self._json({"error": "invalid_patch", "detail": msg}, status=400)

            if updated is None:
                return self._json({"error": "task_not_found"}, status=404)

            return self._json(updated if getattr(self.server, "dry_run", False) else {"ok": True, "task": updated})

        # New unambiguous endpoint: PATCH /v1/tasks/by-rel-path {rel_path, patch:{...}} OR flat keys.
        if path == "/v1/tasks/by-rel-path":
            body = self._read_json_body(max_bytes=64_000)
            if body is None:
                return

            rel_path = str(body.get("rel_path") or body.get("relPath") or "").strip()
            if not rel_path:
                return self._json({"error": "missing_rel_path"}, status=400)

            patch_obj = body.get("patch")
            if patch_obj is None:
                # Accept flat patch keys at top-level too.
                patch_obj = {k: v for k, v in body.items() if k not in {"rel_path", "relPath"}}

            if not isinstance(patch_obj, dict):
                return self._json({"error": "invalid_patch", "detail": "patch must be an object"}, status=400)

            try:
                updated = self.server.update_task_by_rel_path(rel_path, patch_obj)
            except ValueError as e:
                msg = str(e)
                if msg == "invalid_status":
                    return self._json({"error": "invalid_status", "allowed": sorted(list(STATUS_VALUES))}, status=400)
                if msg.startswith("invalid_patch_keys"):
                    return self._json({"error": "invalid_patch_keys", "detail": msg}, status=400)
                return self._json({"error": "invalid_patch", "detail": msg}, status=400)

            if updated is None:
                return self._json({"error": "task_not_found"}, status=404)

            return self._json(updated)

        return self._json({"error": "not_found"}, status=404)

    def _read_json_body(self, max_bytes: int) -> Optional[Dict[str, Any]]:
        try:
            length = int(self.headers.get("content-length") or "0")
        except Exception:
            length = 0
        if length <= 0:
            self._json({"error": "missing_body"}, status=400)
            return None
        if length > max_bytes:
            self._json({"error": "body_too_large"}, status=413)
            return None
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            self._json({"error": "invalid_json"}, status=400)
            return None

    def _json(self, obj: Any, status: int = 200):
        data = _json_bytes(obj)
        self.send_response(status)
        self.send_header("content-type", "application/json; charset=utf-8")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class EntitydServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True

    def __init__(self, server_address, RequestHandlerClass, config: Config, verbose: bool = False):
        super().__init__(server_address, RequestHandlerClass)
        self.config = config
        self.verbose = verbose
        self.dry_run = _is_truthy_env(DRY_RUN_ENV)

    def update_task_status(self, task_id: str, new_status: str) -> Optional[Dict[str, Any]]:
        found = _resolve_task_path(self.config.workspace_root, task_id)
        if not found:
            return None
        rel_path, abs_path = found
        return self.update_task_by_rel_path(rel_path, {"status": new_status})

    def update_task_by_rel_path(self, rel_path: str, patch: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Apply a patch to a task file identified by rel_path.

        rel_path is the unique identifier (task IDs can collide across projects).

        Allowed patch keys (all optional):
        - status: str (one of STATUS_VALUES)
        - title: str
        - due: str | None
        - tags: list[str] | str (comma-separated)
        - context: str | None
        - energy: str | None

        Returns a small JSON object describing what changed. In dry-run mode it
        returns a plan (no write/backups).
        """
        rel_path = str(rel_path or "").strip().lstrip("/")
        if not rel_path:
            return None

        abs_path = self.config.workspace_root / rel_path
        abs_real = _safe_realpath(abs_path)
        if not _is_under(abs_real, self.config.workspace_root):
            raise PermissionError("path outside workspace_root")
        if not abs_real.exists() or not abs_real.is_file():
            return None

        allowed = {"status", "title", "due", "tags", "context", "energy"}
        unknown_keys = sorted([k for k in (patch or {}).keys() if k not in allowed])
        if unknown_keys:
            raise ValueError(f"invalid_patch_keys: {unknown_keys}")

        # Normalize fields + validate.
        norm: Dict[str, Any] = {}
        if "status" in patch:
            s = str(patch.get("status") or "").strip().lower()
            if s not in STATUS_VALUES:
                raise ValueError("invalid_status")
            norm["status"] = s
        if "title" in patch:
            t = patch.get("title")
            if t is None:
                raise ValueError("title_cannot_be_null")
            norm["title"] = str(t).strip()
        if "due" in patch:
            d = patch.get("due")
            norm["due"] = (str(d).strip() if d is not None and str(d).strip() else None)
        if "context" in patch:
            c = patch.get("context")
            norm["context"] = (str(c).strip() if c is not None and str(c).strip() else None)
        if "energy" in patch:
            e = patch.get("energy")
            norm["energy"] = (str(e).strip() if e is not None and str(e).strip() else None)
        if "tags" in patch:
            tags_val = patch.get("tags")
            tags: List[str] = []
            if tags_val is None:
                tags = []
            elif isinstance(tags_val, list):
                tags = [str(x).strip() for x in tags_val if str(x).strip()]
            else:
                # Accept comma-separated string.
                tags = [t.strip() for t in str(tags_val).split(",") if t.strip()]
            norm["tags"] = tags

        with FileLock(self.config.lock_file):
            content = abs_real.read_text(encoding="utf-8")
            fm_raw, before, after = _extract_frontmatter(content)
            if fm_raw is None:
                raise ValueError("task missing frontmatter")

            fm_old = _parse_frontmatter_light(fm_raw)
            # Snapshot old values for response.
            old_snapshot = {
                "status": _normalize_status(str(fm_old.get("status") or "")),
                "title": str(fm_old.get("title") or ""),
                "due": (str(fm_old.get("due") or "").strip() or None),
                "tags": fm_old.get("tags") if isinstance(fm_old.get("tags"), list) else [],
                "context": (str(fm_old.get("context") or "").strip() or None),
                "energy": (str(fm_old.get("energy") or "").strip() or None),
            }

            fm_new = dict(fm_old)
            for k, v in norm.items():
                if v is None:
                    # Remove key rather than writing null, to keep frontmatter clean.
                    fm_new.pop(k, None)
                else:
                    fm_new[k] = v

            fm_new_rendered = _render_frontmatter_yaml(fm_new)
            new_content = f"{before}---\n{fm_new_rendered}\n---{after}"

            if getattr(self, "dry_run", False):
                return {
                    "ok": True,
                    "dry_run": True,
                    "rel_path": rel_path,
                    "old": old_snapshot,
                    "new": {k: (fm_new.get(k) if k in fm_new else None) for k in allowed},
                    "would_backup": False,
                }

            _backup_file(abs_real, self.config.backups_dir, rel_tag=rel_path)
            _atomic_write_bytes(abs_real, new_content.encode("utf-8"))

        return {"ok": True, "rel_path": rel_path, "task": {**old_snapshot, **{k: (fm_new.get(k) if k in fm_new else None) for k in allowed}}}


def _url_decode(s: str) -> str:
    s = s.replace("+", " ")

    def repl(m):
        try:
            return bytes([int(m.group(1), 16)]).decode("utf-8", errors="replace")
        except Exception:
            return m.group(0)

    return re.sub(r"%([0-9A-Fa-f]{2})", repl, s)


def _parse_query(qs: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not qs:
        return out
    for part in qs.split("&"):
        if not part:
            continue
        if "=" in part:
            k, v = part.split("=", 1)
        else:
            k, v = part, ""
        k = _url_decode(k)
        v = _url_decode(v)
        if k:
            out[k] = v
    return out


def ensure_config_exists(path: Path, workspace_root: Path, port: int, backups_dir: Path, lock_file: Path) -> None:
    """Create an example config if missing (token is generated and stored, but not printed)."""
    if path.exists():
        return

    path.parent.mkdir(parents=True, exist_ok=True)
    backups_dir.mkdir(parents=True, exist_ok=True)
    lock_file.parent.mkdir(parents=True, exist_ok=True)

    token = os.urandom(32).hex()
    cfg = {
        "workspace_root": str(workspace_root),
        "port": port,
        "token_sha256": _sha256_hex(token),
        # Store plaintext token only for bootstrap convenience.
        "token": token,
        "backups_dir": str(backups_dir),
        "lock_file": str(lock_file),
    }

    data = _json_bytes(cfg)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="entityd — localhost-only entity daemon")
    ap.add_argument("--config", default=DEFAULT_CONFIG_PATH, help="config path (default: %(default)s)")
    ap.add_argument("--init", action="store_true", help="create config if missing (generates token)")
    ap.add_argument("--port", type=int, default=None, help="override port")
    ap.add_argument("--workspace-root", default=None, help="override workspace root")
    ap.add_argument("--verbose", action="store_true", help="enable request logging")
    args = ap.parse_args(argv)

    cfg_path = Path(os.path.expanduser(args.config))

    default_workspace = os.environ.get("OPENCLAW_WORKSPACE_DIR") or os.path.expanduser("~/.openclaw/workspace")
    workspace_root = _safe_realpath(Path(os.path.expanduser(args.workspace_root or default_workspace)))

    port = int(args.port or DEFAULT_PORT)

    backups_dir = Path(DEFAULT_STATE_DIR) / "backups"
    lock_file = Path(DEFAULT_STATE_DIR) / "lock"

    if args.init:
        ensure_config_exists(
            cfg_path,
            workspace_root=workspace_root,
            port=port,
            backups_dir=backups_dir,
            lock_file=lock_file,
        )

    config = Config.load(cfg_path)

    if args.port:
        config.port = port
    if args.workspace_root:
        config.workspace_root = workspace_root

    if not config.workspace_root.is_absolute():
        raise ValueError("workspace_root must be absolute")

    addr = ("127.0.0.1", int(config.port))
    httpd = EntitydServer(addr, EntitydHandler, config=config, verbose=bool(args.verbose))

    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        return 0
    finally:
        httpd.server_close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
