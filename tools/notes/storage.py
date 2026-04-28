"""Filesystem layer for notes: directory, locking, frontmatter R/W, eviction."""

import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

try:
    import fcntl  # POSIX
except ImportError:
    fcntl = None  # type: ignore[assignment]
    try:
        import msvcrt  # Windows
    except ImportError:
        msvcrt = None  # type: ignore[assignment]

from . import parsing

NOTES_DIR: Path = Path(__file__).resolve().parent.parent.parent / "memory"

# Files we've already complained about being unable to evict — keeps the
# diagnostic from spamming once per turn for the same stuck file.
_EVICT_WARNED: set[str] = set()


@contextmanager
def _locked_notes_dir():
    """Hold an exclusive flock on memory/.lock for the body of the with block.

    Serialises load/evict and write paths against another agent process or an
    external editor mutating memory/. Caller must ensure NOTES_DIR exists.
    Held only across the brief filesystem ops, never while talking to the API.
    """
    lock_path = NOTES_DIR / ".lock"
    with open(lock_path, "a") as f:
        if fcntl is not None:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        elif msvcrt is not None:
            # Windows: msvcrt.locking locks a byte range on the file. Lock 1 byte
            # at offset 0; LK_LOCK blocks until the lock is acquired.
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            # No locking primitive available; serialisation is best-effort.
            yield


def _write_frontmatter(path: Path, meta: dict[str, str], body: str) -> None:
    lines = ["---"]
    for k, v in meta.items():
        lines.append(f"{k}: {v}")
    lines.append("---")
    lines.append("")
    path.write_text("\n".join(lines) + "\n" + body.rstrip() + "\n")


def _read_frontmatter(path: Path) -> tuple[dict[str, str], str]:
    lines = path.read_text().split("\n")
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"Missing opening --- in {path.name}")
    end_idx = next(
        (i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---"),
        None,
    )
    if end_idx is None:
        raise ValueError(f"Missing closing --- in {path.name}")

    meta: dict[str, str] = {}
    for line in lines[1:end_idx]:
        if not line.strip():
            continue
        if ":" not in line:
            raise ValueError(f"Bad frontmatter line in {path.name}: {line!r}")
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip()

    body = "\n".join(lines[end_idx + 1 :]).strip()
    return meta, body


def _iter_note_files() -> Iterator[Path]:
    if not NOTES_DIR.exists():
        return iter(())
    return iter(sorted(NOTES_DIR.glob("*.md")))


def _find_by_id(note_id: str) -> Path | None:
    if not NOTES_DIR.exists() or not note_id:
        return None
    matches = list(NOTES_DIR.glob(f"{note_id}_*.md"))
    return matches[0] if len(matches) == 1 else None


def _load_active_notes() -> list[dict]:
    """Read all note files, evicting any whose `expires_at` has passed.

    Wrapped in a directory-wide flock so concurrent agent processes (or an
    external editor) can't observe a half-evicted state.
    """
    if not NOTES_DIR.exists():
        return []
    notes: list[dict] = []
    now = parsing._now()
    with _locked_notes_dir():
        for path in _iter_note_files():
            try:
                meta, body = _read_frontmatter(path)
            except (ValueError, OSError) as e:
                print(f"[notes] skipping malformed file {path.name}: {e}")
                continue
            expires_at_raw = meta.get("expires_at", "")
            expires_at = None
            if expires_at_raw:
                try:
                    expires_at = parsing._parse_iso(expires_at_raw)
                except ValueError:
                    print(f"[notes] skipping {path.name}: bad expires_at {expires_at_raw!r}")
                    continue
                if expires_at < now:
                    try:
                        path.unlink()
                    except OSError as exc:
                        if path.name not in _EVICT_WARNED:
                            _EVICT_WARNED.add(path.name)
                            print(
                                f"[notes] failed to evict {path.name}: {exc}",
                                file=sys.stderr,
                            )
                    else:
                        _EVICT_WARNED.discard(path.name)
                        label = meta.get("slug", "") or meta.get("id", "?")
                        print(f"[notes] expired note {label!r} removed")
                    continue
            notes.append(
                {
                    "id": meta.get("id", ""),
                    "slug": meta.get("slug", ""),
                    "body": body,
                    "created_at": meta.get("created_at", ""),
                    "expires_at": expires_at_raw or None,
                }
            )
    notes.sort(key=lambda n: n["created_at"])
    return notes
