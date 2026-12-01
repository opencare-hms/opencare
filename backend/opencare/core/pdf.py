# SPDX-License-Identifier: AGPL-3.0-or-later
"""Renderer PDF minimale dietro ``PdfRenderer`` (docs/01 §12.2).

WeasyPrint non è disponibile su Windows senza GTK e il progetto non usa
Docker: questa implementazione è il fallback documentato. Produce PDF 1.4
validi con Helvetica e codifica Latin-1, impaginazione a righe e piè di pagina
con numero di pagina. Il contenuto è deterministico: stessi byte a parità di
testo, requisito per gli hash dei documenti firmati.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Protocol

PAGE_WIDTH = 595
PAGE_HEIGHT = 842
MARGIN_X = 50
MARGIN_TOP = 780
LINE_HEIGHT = 14
LINES_PER_PAGE = 46
MAX_CHARS = 88


class PdfRenderer(Protocol):
    def render(
        self, *, title: str, lines: Iterable[str], footer: str | None = None
    ) -> bytes: ...


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _encode(text: str) -> str:
    """Latin-1 con sostituzione: i caratteri fuori repertorio diventano '?'."""
    return text.encode("latin-1", "replace").decode("latin-1")


def _wrap(line: str, width: int = MAX_CHARS) -> list[str]:
    line = line.rstrip()
    if not line:
        return [""]
    words = line.split(" ")
    rows: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width:
            current = candidate
            continue
        if current:
            rows.append(current)
        while len(word) > width:
            rows.append(word[:width])
            word = word[width:]
        current = word
    rows.append(current)
    return rows


class SimplePdfRenderer:
    """Fallback senza dipendenze: testo, impaginazione e numero di pagina."""

    name = "opencare-simple-pdf/1.0"

    def render(
        self, *, title: str, lines: Iterable[str], footer: str | None = None
    ) -> bytes:
        body: list[str] = [_encode(title), ""]
        for line in lines:
            body.extend(_encode(row) for row in _wrap(line))
        pages = [
            body[index : index + LINES_PER_PAGE]
            for index in range(0, max(len(body), 1), LINES_PER_PAGE)
        ] or [[""]]

        # Gli oggetti 1 (catalogo) e 2 (albero pagine) sono riservati.
        objects: list[bytes] = [b"", b""]

        def add(content: str) -> int:
            objects.append(_encode(content).encode("latin-1"))
            return len(objects)

        font_id = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
        page_ids: list[int] = []
        for number, page_lines in enumerate(pages, start=1):
            commands = [
                "BT",
                f"/F1 10 Tf {MARGIN_X} {MARGIN_TOP} Td {LINE_HEIGHT} TL",
            ]
            for row in page_lines:
                commands.append(f"({_escape(row)}) Tj T*")
            commands.append("ET")
            if footer:
                label = f"{footer} — pagina {number}/{len(pages)}"
                commands.append(
                    f"BT /F1 8 Tf {MARGIN_X} 30 Td ({_escape(_encode(label))}) Tj ET"
                )
            stream = "\n".join(commands)
            content_id = add(
                f"<< /Length {len(stream.encode('latin-1'))} >>\nstream\n{stream}\nendstream"
            )
            page_ids.append(len(objects) + 1)
            add(
                "<< /Type /Page /Parent 2 0 R "
                f"/MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            )

        objects[0] = _encode(
            "<< /Type /Catalog /Pages 2 0 R >>"
        ).encode("latin-1")
        objects[1] = _encode(
            f"<< /Type /Pages /Kids [{' '.join(f'{pid} 0 R' for pid in page_ids)}] "
            f"/Count {len(page_ids)} >>"
        ).encode("latin-1")

        buffer = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = []
        for index, obj in enumerate(objects, start=1):
            offsets.append(len(buffer))
            buffer.extend(f"{index} 0 obj\n".encode("latin-1"))
            buffer.extend(obj)
            buffer.extend(b"\nendobj\n")
        xref_at = len(buffer)
        buffer.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
        buffer.extend(b"0000000000 65535 f \n")
        for offset in offsets:
            buffer.extend(f"{offset:010d} 00000 n \n".encode("latin-1"))
        buffer.extend(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
                f"startxref\n{xref_at}\n%%EOF\n"
            ).encode("latin-1")
        )
        return bytes(buffer)


def render_report_lines(
    *,
    patient_name: str,
    chart_number: str,
    kind: str,
    version_no: int,
    author: str,
    created_at: str,
    sections: Sequence[tuple[str, str]],
    plain_text: str,
    diagnosis: str | None,
    icd10_code: str | None,
    body_hash: str,
    signature: str | None,
) -> list[str]:
    """Compone il testo del referto in modo stabile (per hash e PDF)."""
    lines = [
        f"Paziente: {patient_name} ({chart_number})",
        f"Tipo: {kind} — versione {version_no}",
        f"Autore: {author} — {created_at}",
        "",
    ]
    for heading, text in sections:
        if heading:
            lines.append(heading.upper())
        lines.extend(text.splitlines() or [""])
        lines.append("")
    if plain_text:
        lines.append("TESTO")
        lines.extend(plain_text.splitlines())
        lines.append("")
    if diagnosis:
        lines.append("DIAGNOSI")
        lines.append(diagnosis)
        if icd10_code:
            lines.append(f"Codice ICD: {icd10_code}")
        lines.append("")
    lines.append(f"Hash SHA-256 del contenuto: {body_hash}")
    if signature:
        lines.append(f"Firma: {signature}")
    return lines


def html_to_text(html: str) -> list[str]:
    """Testo leggibile da HTML semplice, per il renderer testuale."""
    import html as html_module
    import re

    text = re.sub(r"(?is)<(script|style).*?</\1>", "", html)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(p|div|h[1-6]|li|tr|section|article)>\s*", "\n\n", text)
    text = re.sub(r"(?i)<(p|div|h[1-6]|li|tr|section|article)[^>]*>\s*", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html_module.unescape(text)
    lines = [line.strip() for line in text.splitlines()]
    collapsed: list[str] = []
    for line in lines:
        if not line and collapsed and not collapsed[-1]:
            continue
        collapsed.append(line)
    return collapsed


__all__ = [
    "PdfRenderer",
    "SimplePdfRenderer",
    "html_to_text",
    "render_report_lines",
]
