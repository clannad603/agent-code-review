import re
from dataclasses import dataclass
from typing import Callable, List, Optional


@dataclass(frozen=True)
class DiffLine:
    diff_line: int
    file: str
    old_line: Optional[int]
    new_line: Optional[int]
    content: str
    kind: str


HUNK_RE = re.compile(r"@@ -(?P<old>\d+)(?:,\d+)? \+(?P<new>\d+)(?:,\d+)? @@")


def parse_unified_diff(diff: str) -> List[DiffLine]:
    current_file = "submitted.diff"
    old_line: Optional[int] = None
    new_line: Optional[int] = None
    parsed: List[DiffLine] = []

    for index, raw_line in enumerate(diff.splitlines(), start=1):
        if raw_line.startswith("diff --git "):
            current_file = _file_from_git_header(raw_line) or current_file
            parsed.append(DiffLine(index, current_file, None, None, raw_line, "meta"))
            continue
        if raw_line.startswith("+++ "):
            current_file = raw_line[4:].strip().removeprefix("b/") or current_file
            parsed.append(DiffLine(index, current_file, None, None, raw_line, "meta"))
            continue
        if raw_line.startswith("@@"):
            old_line, new_line = _hunk_start(raw_line)
            parsed.append(DiffLine(index, current_file, old_line, new_line, raw_line, "meta"))
            continue
        if raw_line.startswith("+") and not raw_line.startswith("+++"):
            parsed.append(DiffLine(index, current_file, None, new_line, raw_line[1:], "add"))
            if new_line is not None:
                new_line += 1
            continue
        if raw_line.startswith("-") and not raw_line.startswith("---"):
            parsed.append(DiffLine(index, current_file, old_line, None, raw_line[1:], "delete"))
            if old_line is not None:
                old_line += 1
            continue
        parsed.append(DiffLine(index, current_file, old_line, new_line, raw_line[1:] if raw_line.startswith(" ") else raw_line, "context"))
        if old_line is not None:
            old_line += 1
        if new_line is not None:
            new_line += 1

    return parsed


def first_changed_line(diff: str) -> DiffLine:
    return _first_match(diff, lambda line: line.kind in ("add", "delete"))


def first_added_line(diff: str) -> DiffLine:
    return _first_match(diff, lambda line: line.kind == "add")


def first_added_containing(diff: str, *needles: str) -> DiffLine:
    lowered_needles = tuple(needle.lower() for needle in needles)
    return _first_match(
        diff,
        lambda line: line.kind == "add" and any(needle in line.content.lower() for needle in lowered_needles),
    )


def finding_line(location: DiffLine) -> int:
    return location.new_line or location.old_line or location.diff_line


def _first_match(diff: str, predicate: Callable[[DiffLine], bool]) -> DiffLine:
    parsed = parse_unified_diff(diff)
    for line in parsed:
        if predicate(line):
            return line
    return DiffLine(1, "submitted.diff", None, None, "", "meta")


def _hunk_start(line: str):
    match = HUNK_RE.search(line)
    if not match:
        return None, None
    return int(match.group("old")), int(match.group("new"))


def _file_from_git_header(line: str) -> Optional[str]:
    parts = line.split()
    if len(parts) < 4:
        return None
    return parts[3].removeprefix("b/")
