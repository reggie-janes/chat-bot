"""Append-only Markdown session log with replay-safe parsing.

Persists every REPL turn to disk so a session survives ungraceful exits and
can be resumed via `/resume`. The format is human-readable Markdown — each
event is a `##` section whose header encodes role + metadata. Tool-call
arguments and tool results are wrapped in 4-backtick fences so 3-backtick
content (markdown from `web_fetch`, etc.) round-trips cleanly.
"""

import re
import secrets
from datetime import datetime
from pathlib import Path
from typing import IO

_FENCE = "````"
_HEADER_RE = re.compile(
    r"^## \[(?P<ts>[^\]]+)\] (?P<role>user|assistant|tool|system)(?: (?P<extras>.*))?$"
)
_TOOL_CALL_RE = re.compile(r"^### tool_call (?P<id>\S+) (?P<name>\S+)\s*$")


class _TruncatedSection(Exception):
    """A section ended mid-payload. Tolerated only on the file's last section."""


class SessionLog:
    """One file in append mode; every write is flushed immediately.

    Creation is lazy — the file is not touched on disk until the first
    append. This way a session that starts and then immediately runs
    `/resume` or `/clear` doesn't leave a header-only stub behind.
    """

    def __init__(self, path: Path):
        self.path = path
        self._fp: IO[str] | None = None
        self._header_needed = not path.exists()

    def _ensure_open(self) -> None:
        if self._fp is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._fp = open(self.path, "a", encoding="utf-8")
            if self._header_needed:
                self._fp.write(f"# Session {self.path.stem}\n")
                self._header_needed = False

    def close(self) -> None:
        if self._fp is not None and not self._fp.closed:
            self._fp.close()

    def append_user(self, content: str, ts: str) -> None:
        self._write(f"\n## [{ts}] user\n\n{content}\n")

    def append_assistant(
        self, content: str | None, tool_calls: list | None, ts: str
    ) -> None:
        out = [f"\n## [{ts}] assistant\n"]
        if content:
            out.append(f"\n{content}\n")
        for tc in tool_calls or []:
            fn = tc.get("function", {})
            name = fn.get("name", "?")
            args = fn.get("arguments", "") or ""
            out.append(
                f"\n### tool_call {tc['id']} {name}\n{_FENCE}\n{args}\n{_FENCE}\n"
            )
        self._write("".join(out))

    def append_tool(
        self, tool_call_id: str, tool_name: str, content: str, ts: str
    ) -> None:
        self._write(
            f"\n## [{ts}] tool {tool_call_id} {tool_name}\n"
            f"{_FENCE}\n{content}\n{_FENCE}\n"
        )

    def append_system_note(self, content: str, ts: str) -> None:
        self._write(f"\n## [{ts}] system\n\n{content}\n")

    def _write(self, text: str) -> None:
        self._ensure_open()
        assert self._fp is not None  # narrow for the type checker
        self._fp.write(text)
        self._fp.flush()

    @classmethod
    def create_new(cls, root: Path) -> "SessionLog":
        ts = datetime.now().strftime("%Y-%m-%dT%H-%M-%SZ")
        suffix = secrets.token_hex(4)
        return cls(root / f"{ts}_{suffix}.md")

    @classmethod
    def open_existing(cls, path: Path) -> "SessionLog":
        return cls(path)


def parse_session_file(path: Path) -> list[dict]:
    """Rebuild an OpenAI-format message list (no system message) from a session file.

    A truncated trailing section (typical of an ungraceful exit) is dropped
    silently. A malformed earlier section still raises.
    """
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")

    headers: list[tuple[int, dict]] = []
    for i, line in enumerate(lines):
        m = _HEADER_RE.match(line)
        if m:
            headers.append((i, m.groupdict()))

    messages: list[dict] = []
    for idx, (start, header) in enumerate(headers):
        end = headers[idx + 1][0] if idx + 1 < len(headers) else len(lines)
        body = lines[start + 1 : end]
        try:
            messages.append(_parse_section(header, body))
        except _TruncatedSection:
            if idx == len(headers) - 1:
                break
            raise
    return messages


def _parse_section(header: dict, body: list[str]) -> dict:
    role = header["role"]
    ts = header["ts"]
    extras = (header.get("extras") or "").strip()

    if role == "user":
        return {"role": "user", "content": _join_strip(body), "_ts": ts}

    if role == "system":
        return {"role": "system", "content": _join_strip(body), "_ts": ts}

    if role == "tool":
        parts = extras.split(maxsplit=1)
        if len(parts) < 2:
            raise _TruncatedSection("tool header missing call_id or name")
        call_id = parts[0]
        content, _ = _read_fence(body, 0)
        return {
            "role": "tool",
            "tool_call_id": call_id,
            "content": content,
            "_ts": ts,
        }

    if role == "assistant":
        content_lines: list[str] = []
        tool_calls: list[dict] = []
        i = 0
        while i < len(body):
            tcm = _TOOL_CALL_RE.match(body[i])
            if tcm:
                args, after = _read_fence(body, i + 1)
                tool_calls.append(
                    {
                        "id": tcm["id"],
                        "type": "function",
                        "function": {"name": tcm["name"], "arguments": args},
                    }
                )
                i = after
            else:
                content_lines.append(body[i])
                i += 1
        content = "\n".join(content_lines).strip()
        msg: dict = {
            "role": "assistant",
            "content": content or None,
            "_ts": ts,
        }
        if tool_calls:
            msg["tool_calls"] = tool_calls
        return msg

    raise _TruncatedSection(f"unknown role {role!r}")


def _join_strip(body: list[str]) -> str:
    return "\n".join(body).strip()


def _read_fence(body: list[str], start: int) -> tuple[str, int]:
    """Read the next `_FENCE`-delimited block starting at-or-after `start`.

    Returns (inner_text, index_after_closing_fence).
    """
    i = start
    while i < len(body) and body[i].rstrip() != _FENCE:
        i += 1
    if i >= len(body):
        raise _TruncatedSection("missing opening fence")
    j = i + 1
    while j < len(body) and body[j].rstrip() != _FENCE:
        j += 1
    if j >= len(body):
        raise _TruncatedSection("missing closing fence")
    return "\n".join(body[i + 1 : j]), j + 1
