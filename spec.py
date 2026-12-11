"""Load a spec (PDF or text) and split it into requirements and rules.

Spec layout the parser expects:

    REQ-101 Seat selection
    A user can select up to 6 seats per booking.
    - Selecting a 7th seat shows the error "Maximum 6 seats per booking".
"""
from __future__ import annotations

import re
from pathlib import Path

from .models import Requirement

HEADER_RE = re.compile(r"^(REQ-\d+)\s*[:\-]?\s*(.+)$")
BULLET_RE = re.compile(r"^[-\u2022*\u00b7]\s+(.*)$")


def parse_spec_text(text: str) -> list[Requirement]:
    reqs: list[Requirement] = []
    cur: dict | None = None

    def flush() -> None:
        if cur is None:
            return
        rules = ([" ".join(cur["stmt"])] if cur["stmt"] else []) + cur["bullets"]
        reqs.append(Requirement(cur["id"], cur["title"], rules))

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        header = HEADER_RE.match(line)
        if header:
            flush()
            cur = {"id": header.group(1), "title": header.group(2).strip(), "stmt": [], "bullets": []}
            continue
        if cur is None:
            continue  # document title / preamble
        bullet = BULLET_RE.match(line)
        if bullet:
            cur["bullets"].append(bullet.group(1).strip())
        elif cur["bullets"]:
            cur["bullets"][-1] += " " + line  # wrapped bullet
        else:
            cur["stmt"].append(line)
    flush()
    return reqs


def load_spec(path: Path) -> list[Requirement]:
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError("Reading PDFs needs pypdf: pip install pypdf") from exc
        text = "\n".join((page.extract_text() or "") for page in PdfReader(str(path)).pages)
    else:
        text = path.read_text(encoding="utf-8")
    reqs = parse_spec_text(text)
    if not reqs:
        raise ValueError(f"No requirements (REQ-<number> headings) found in {path.name}")
    return reqs
