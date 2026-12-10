"""Bounded local extraction. Only reviewed excerpts become learning resources."""

from dataclasses import dataclass
from hashlib import sha256
import csv
import json
from io import BytesIO, StringIO
from pathlib import PurePath
import re
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

MAX_BYTES = 2_000_000
MAX_TEXT = 60_000
MAX_SECTIONS = 80


@dataclass(frozen=True)
class Section:
    title: str
    body: str
    number: int


@dataclass(frozen=True)
class Document:
    name: str
    digest: str
    sections: tuple[Section, ...]


def xml_part(archive, name):
    item = archive.getinfo(name)
    if item.file_size > 500_000 or item.flag_bits & 1:
        raise ValueError("A document part is too large or encrypted.")
    raw = archive.read(item)
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)", raw, flags=re.I) or b"\0" in raw:
        raise ValueError("Unsupported XML encoding or declarations.")
    return ElementTree.fromstring(raw)


def docx_text(data):
    with ZipFile(BytesIO(data)) as archive:
        root = xml_part(archive, "word/document.xml")
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    lines = []
    for paragraph in root.iter(ns + "p"):
        text = "".join(node.text or "" for node in paragraph.iter(ns + "t"))
        style = paragraph.find(f"{ns}pPr/{ns}pStyle")
        if style is not None and style.get(ns + "val", "").casefold().startswith(
            ("heading", "title")
        ):
            text = "# " + text
        lines.append(text)
    return "\n".join(lines)


def slides(data):
    presentation = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    drawing = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    rel = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    with ZipFile(BytesIO(data)) as archive:
        layout = xml_part(archive, "ppt/presentation.xml")
        links = {r.get("Id"): r.get("Target", "") for r in
                 xml_part(archive, "ppt/_rels/presentation.xml.rels")
                 if r.get("TargetMode") != "External"}
        order = layout.findall(f"{presentation}sldIdLst/{presentation}sldId")
        if len(order) > MAX_SECTIONS:
            raise ValueError("Use up to 80 slides.")
        for number, slide in enumerate(order, 1):
            target = links[slide.attrib[rel]].removeprefix("/ppt/")
            if not re.fullmatch(r"slides/slide[0-9]+\.xml", target):
                raise ValueError("Unsupported slide reference.")
            root = xml_part(archive, "ppt/" + target)
            lines = ["".join(t.text or "" for t in para.iter(drawing + "t"))
                     for para in root.iter(drawing + "p")]
            lines = [line.strip() for line in lines if line.strip()]
            if lines:
                yield lines[0], "\n".join(lines[1:] or lines)


def structured_sections(ext, data):
    if ext == ".pptx":
        yield from slides(data)
        return
    text = data.decode("utf-8-sig")
    if ext == ".csv":
        rows = csv.DictReader(StringIO(text), strict=True)
        if rows.fieldnames != ["title", "body"]:
            raise ValueError("Use CSV column headers title,body.")
    else:
        rows = json.loads(text)
        if not isinstance(rows, list):
            raise ValueError("Use a JSON array of title and body records.")
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"title", "body"}:
            raise ValueError("Each section needs a title and body.")
        yield row["title"], row["body"]


def pdf_text(data):
    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
    except ImportError as exc:
        raise ValueError(
            "PDF extraction requires the optional pypdf package. TXT, Markdown and DOCX work locally."
        ) from exc
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted or len(reader.pages) > 30:
            raise ValueError("Use an unencrypted PDF of up to 30 pages.")
        return "\n".join(
            f"# Page {i}\n{page.extract_text()}"
            for i, page in enumerate(reader.pages, 1)
        )
    except PdfReadError as exc:
        raise ValueError("This PDF could not be parsed.") from exc


def extract(name, data):
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Upload a document under 2 MB.")
    name = PurePath(name.replace("\\", "/")).name[:160]
    ext = PurePath(name).suffix.casefold()
    try:
        if ext in {".csv", ".json", ".pptx"}:
            sections = []
            size = 0
            for title, body in structured_sections(ext, data):
                if not all(isinstance(v, str) and v.strip() and "\0" not in v for v in (title, body)):
                    raise ValueError("Section titles and bodies must contain text.")
                size += len(title) + len(body)
                if size > MAX_TEXT or len(sections) >= MAX_SECTIONS:
                    raise ValueError("Curriculum exceeds the text or section limit.")
                sections.append(Section(title.strip()[:120], body.strip(), len(sections) + 1))
            if not sections:
                raise ValueError("The curriculum contains no text sections.")
            return Document(name, sha256(data).hexdigest(), tuple(sections))
        if ext in {".txt", ".md"}:
            content = data.decode("utf-8-sig")
        elif ext == ".docx":
            content = docx_text(data)
        elif ext == ".pdf":
            content = pdf_text(data)
        else:
            raise ValueError("Use TXT, Markdown, DOCX, PPTX, CSV, JSON or text-based PDF.")
    except (
        UnicodeError,
        BadZipFile,
        KeyError,
        ElementTree.ParseError,
        RuntimeError,
        csv.Error,
    ) as exc:
        raise ValueError(
            "The document is corrupt or uses an unsupported encoding."
        ) from exc
    if len(content) > MAX_TEXT or "\0" in content:
        raise ValueError(
            "Document text exceeds 60,000 characters or contains binary data."
        )
    sections = []
    title, lines = name, []

    def append_section():
        body = "\n".join(lines).strip()
        if body:
            sections.append(Section(title[:120], body, len(sections) + 1))

    for line in content.splitlines():
        heading = re.match(
            r"^\s*(?:#{1,6}\s+|(?:unit|module|chapter)\s+\d+\s*[:.\-]\s*)(.+)$",
            line,
            re.I,
        )
        if heading:
            append_section()
            title, lines = heading[1].strip(), []
        else:
            lines.append(line)
    append_section()
    if not sections or len(sections) > MAX_SECTIONS:
        raise ValueError(
            "Provide selectable text in 1 to 80 sections. Scanned images require transcription."
        )
    return Document(name, sha256(data).hexdigest(), tuple(sections))
