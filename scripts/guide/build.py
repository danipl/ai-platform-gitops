# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "markdown-it-py==4.0.0",
#   "pygments==2.19.2",
#   "playwright>=1.55",
#   "pypdf==6.1.1",
# ]
# ///
"""Build the guide.

  uv run scripts/guide/build.py          update navigation, check links, write the PDF
  uv run scripts/guide/build.py --check  only check (no file is changed)

The Markdown files in docs/guide are the only source. The PDF is made with the
installed Google Chrome, in two passes: the first pass finds the page number of
every heading, the second pass prints them in the table of contents.
"""
from __future__ import annotations

import datetime as dt
import html
import re
import sys
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "docs/guide"
COVER_BG = GUIDE / "images/cover-bg.jpg"
PDF = GUIDE / "ai-platform-engineering-guide.pdf"
REPO_URL = "https://github.com/danipl/ai-platform-gitops/blob/main/"
TITLE = "The AI Platform Engineering Guide"

PARTS = [
    ("Foundations", "What the job is, how a language model works, and why GPU memory decides almost everything.", 1, 3, "#257de0"),
    ("Inference", "How to serve a model to many users: fast, and without wasting the GPU.", 4, 8, "#257de0"),
    ("The GPU platform", "How Kubernetes gives out GPUs, scales models, and how to plan capacity.", 9, 12, "#009a7c"),
    ("The gateway", "One front door for all models: routing, limits, cost, and access.", 13, 15, "#009a7c"),
    ("Knowledge", "How to give a model the right facts at the right moment.", 16, 17, "#e0601f"),
    ("Agents", "Models that act: tools, long tasks, memory, and security.", 18, 20, "#e0601f"),
    ("Training", "How to change a model, and how to operate training on many GPUs.", 21, 22, "#6a4ce2"),
    ("Operations", "How to see, test, and release AI systems, and how all parts fit together.", 23, 25, "#6a4ce2"),
]
APPENDIX = ["glossary.md", "interview-questions.md", "topic-map.md"]
NAV = re.compile(r"<!-- nav -->.*?<!-- /nav -->\n*", re.S)


def chapters() -> list[Path]:
    return sorted(GUIDE.glob("[0-9][0-9]-*.md"))


def title_of(path: Path) -> str:
    return path.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()


# ------------------------------------------------------------------ navigation
def with_navigation(path: Path, before: Path | None, after: Path | None) -> str:
    text = NAV.sub("", path.read_text(encoding="utf-8")).rstrip() + "\n"
    links = [f"← [{title_of(before)}]({before.name})" if before else "", "[Contents](README.md)",
             f"[{title_of(after)}]({after.name}) →" if after else ""]
    bar = "<!-- nav -->\n" + " | ".join(s for s in links if s) + "\n<!-- /nav -->\n"
    head, rest = text.split("\n", 1)
    return f"{head}\n\n{bar}\n{rest.lstrip()}\n{bar}"


def pages_in_order() -> list[Path]:
    return chapters() + [GUIDE / a for a in APPENDIX]


# ----------------------------------------------------------------------- check
def slug(text: str) -> str:
    text = re.sub(r"[`*_]", "", text).lower()
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text)).strip("-")


def check() -> list[str]:
    errors = []
    used_images = set()
    for path in [GUIDE / "README.md", *pages_in_order()]:
        text = path.read_text(encoding="utf-8")
        prose = re.sub(r"```.*?```", "", text, flags=re.S)
        for target in re.findall(r"\]\(([^)\s]+)\)", prose):
            if target.startswith(("http://", "https://")):
                continue
            file, _, anchor = target.partition("#")
            goal = (path.parent / file).resolve() if file else path
            if goal == PDF:
                continue
            if not goal.exists():
                errors.append(f"{path.name}: broken link {target}")
            elif anchor and anchor not in {slug(h) for h in re.findall(r"^#+ (.+)$", goal.read_text(), re.M)}:
                errors.append(f"{path.name}: missing heading {target}")
            if goal.suffix == ".svg":
                used_images.add(goal.name)
        for alt, _ in re.findall(r"!\[(.*?)\]\((.*?)\)", prose):
            if not alt.strip():
                errors.append(f"{path.name}: image without alternative text")
    errors += [f"unused image {p.name}" for p in sorted((GUIDE / "images").glob("*.svg")) if p.name not in used_images]
    if not COVER_BG.exists():
        errors.append(f"missing cover background {COVER_BG.relative_to(ROOT)}")
    numbers = [int(p.name[:2]) for p in chapters()]
    if numbers != list(range(1, PARTS[-1][3] + 1)):
        errors.append(f"chapter files do not match PARTS: {numbers}")
    return errors


# ------------------------------------------------------------- Markdown to HTML
def code_block(source: str, language: str) -> str:
    try:
        lexer = get_lexer_by_name(language or "text")
    except ClassNotFound:
        lexer = get_lexer_by_name("text")
    return f'<div class="code">{highlight(source, lexer, HtmlFormatter(nowrap=False))}</div>'


def to_html(path: Path, sections: list[tuple[int, str, str]]) -> str:
    key = path.stem
    text = NAV.sub("", path.read_text(encoding="utf-8"))
    # Hidden answers are printed open, under a normal label.
    text = re.sub(r"<details>\s*<summary>(.*?)</summary>", r'<div class="answers"><p class="label">\1</p>' + "\n", text)
    text = text.replace("</details>", "</div>")
    md = MarkdownIt("commonmark", {"html": True}).enable("table")
    tokens = md.parse(text)
    for i, tok in enumerate(tokens):
        if tok.type == "heading_open":
            content = tokens[i + 1].content
            ident = key if tok.tag == "h1" else f"{key}--{slug(content)}"
            tok.attrSet("id", ident)
            sections.append((int(tok.tag[1]), re.sub(r"[`*]", "", content), ident))
        if tok.type == "inline":
            for child in tok.children or []:
                if child.type == "link_open":
                    child.attrSet("href", pdf_link(path, child.attrGet("href")))
                if child.type == "image":
                    child.attrSet("src", (path.parent / child.attrGet("src")).resolve().as_uri())
    out = []
    # Render fences by hand to colour them; markdown-it renders the rest.
    md.add_render_rule("fence", lambda self, t, i, o, e: code_block(t[i].content, t[i].info.strip()))
    out = md.renderer.render(tokens, md.options, {})
    out = re.sub(r"<blockquote>\s*<p>\[!(\w+)\]\s*",
                 lambda m: f'<blockquote class="call {m[1].lower()}"><p class="label">{m[1].title()}</p><p>', out)
    out = out.replace("<blockquote>\n<p><strong>In one sentence:", '<blockquote class="lead">\n<p><strong>In one sentence:')
    out = re.sub(r"<code>(--?\w+)", r'<code><span class="flag">\1</span>', out)
    out = re.sub(r"<table>.*?</table>", lambda m: m[0].replace("<table>", '<table class="long">') if m[0].count("<tr>") > 16 else m[0], out, flags=re.S)
    out = re.sub(r"<p>(<img [^>]*?>)</p>", r"<figure>\1</figure>", out)
    out = improve_page_breaks(out)
    return out


def improve_page_breaks(html_text: str) -> str:
    """Prevent awkward page splits between headings, lead-in lines, and visual blocks."""
    # Match a single <p>...</p> without ever crossing another block element.
    p_tag = r'<p(?:\s+class="lead-in")?>(?:(?!</?(?:p|div|table|ul|ol|h[1-6]|figure|blockquote)\b).)*?</p>'

    # 1. Never orphan a lead-in paragraph ending with ':' before a list, table, code, or figure.
    html_text = re.sub(
        r"<p>((?:(?!</?(?:p|div|table|ul|ol|h[1-6]|figure|blockquote)\b).)*?:)</p>"
        r'(\s*(?:<ul|<ol|<table|<figure|<div class="code"))',
        r'<p class="lead-in">\1</p>\2',
        html_text,
        flags=re.S,
    )

    # 2. Keep a heading (h2/h3) + 0-2 short intro paragraphs together with an immediately
    #    following figure, compact table, compact code block, or short bullet list (<= 5 items).
    block_re = re.compile(
        r"(<h[23][^>]*>(?:(?!</h[23]>).)*?</h[23]>)"
        rf"((?:\s*{p_tag}){{0,2}})"
        r"\s*"
        r"(<figure>(?:(?!</figure>).)*?</figure>"
        r"|<table>(?:(?!</table>).)*?</table>"
        r'|<div class="code">(?:(?!</div>\s*(?:<|$)).)*?</div></div>'
        r"|<ul[^>]*>(?:(?!</ul>).)*?</ul>)",
        flags=re.S,
    )

    def wrap_if_compact(m: re.Match) -> str:
        heading, intros, body = m.group(1), m.group(2), m.group(3)
        intro_text = re.sub(r"<[^>]+>", "", intros)
        if len(intro_text) > 420:
            return m.group(0)
        if body.startswith("<table>") and body.count("<tr>") > 10:
            return m.group(0)
        if body.startswith('<div class="code">') and body.count("\n") > 18:
            return m.group(0)
        if body.startswith("<ul") and (body.count("<li>") > 5 or len(re.sub(r"<[^>]+>", "", body)) > 550):
            return m.group(0)
        return f'<div class="keep">{heading}{intros}\n{body}</div>'

    html_text = block_re.sub(wrap_if_compact, html_text)

    # 3. Keep short "Check yourself" + its questions + its Answers box together when compact.
    check_re = re.compile(
        r'(<h2[^>]*>Check yourself</h2>\s*<ol>(?:(?!</ol>).)*?</ol>\s*<div class="answers">(?:(?!</div>).)*?</div>)',
        flags=re.S,
    )
    html_text = check_re.sub(
        lambda m: f'<div class="keep">{m.group(1)}</div>'
        if len(re.sub(r"<[^>]+>", "", m.group(1))) <= 1200
        else m.group(0),
        html_text,
    )
    return html_text


def pdf_link(path: Path, href: str) -> str:
    if href.startswith(("http://", "https://")):
        return href
    file, _, anchor = href.partition("#")
    goal = (path.parent / file).resolve() if file else path
    if goal.parent == GUIDE and goal.suffix == ".md":
        stem = "contents" if goal.name == "README.md" else goal.stem
        return f"#{stem}--{anchor}" if anchor else f"#{stem}"
    return REPO_URL + goal.relative_to(ROOT).as_posix()


CSS = """
@page { size: A4; margin: 19mm 19mm 18mm; @bottom-center { content: counter(page); font: 9pt Arial; color: #666; } }
@page plain { margin: 0; @bottom-center { content: none; } }
* { box-sizing: border-box; }
html { font: 10.6pt/1.52 "Helvetica Neue", Arial, "Liberation Sans", sans-serif; color: #191919; }
body { margin: 0; }
a { color: #1c62b3; text-decoration: none; }
h1, h2, h3 { line-height: 1.22; break-after: avoid; break-inside: avoid; }
h1 { font-size: 25pt; margin: 0 0 6mm; letter-spacing: -.01em; }
h2 { font-size: 15.5pt; margin: 7mm 0 2.2mm; }
h3 { font-size: 12pt; margin: 6mm 0 1.5mm; }
p, ul, ol { margin: 0 0 3mm; orphans: 3; widows: 3; }
p.lead-in { break-after: avoid; }
.keep { break-inside: avoid; }
.keep > :last-child { margin-bottom: 3mm; }
li { margin-bottom: 1mm; }
ul, ol { padding-left: 6mm; }
section.chapter { break-before: page; }
figure { margin: 4mm 0 5mm; break-inside: avoid; text-align: center; border: .3mm solid #e4e4e4; border-radius: 2.5mm; padding: 1mm; }
figure img { width: 100%; height: auto; display: block; }
table { width: 100%; border-collapse: collapse; margin: 3mm 0 5mm; font-size: 9.4pt; line-height: 1.4; }
thead { display: table-header-group; }
table, tr { break-inside: avoid; }
table.long { break-inside: auto; }
th { text-align: left; background: #f2f5f9; border-bottom: .4mm solid #b9c6d6; }
th, td { padding: 1.6mm 2.4mm; vertical-align: top; }
td { border-bottom: .2mm solid #e2e2e2; }
code { font: .88em Menlo, "Liberation Mono", monospace; background: #f1f1f1; border-radius: 1mm; padding: .2mm 1mm; overflow-wrap: anywhere; }
.code { margin: 3mm 0 5mm; border: .25mm solid #dcdcdc; border-radius: 2mm; background: #fafafa; break-inside: avoid; }
.code pre { margin: 0; padding: 3mm 3.5mm; font: 8.1pt/1.48 Menlo, "Liberation Mono", monospace; white-space: pre-wrap; overflow-wrap: anywhere; }
.code .err { border: 0; color: inherit; }
.flag { white-space: nowrap; }
.code code { background: none; padding: 0; }
blockquote { margin: 3mm 0 5mm; padding: 3mm 4mm; border-radius: 2mm; background: #f4f4f4; break-inside: avoid; }
blockquote p:last-child, blockquote ul:last-child { margin-bottom: 0; }
blockquote.lead { background: #e9f1fb; font-size: 12.2pt; line-height: 1.45; margin-bottom: 6mm; }
.label { font-weight: 700; margin-bottom: 1mm; }
.call.note { background: #eef3f9; } .call.tip { background: #e6f6ef; }
.call.important { background: #efebfc; } .call.warning { background: #fdf3dc; } .call.caution { background: #fce8e8; }
.answers { break-inside: avoid; margin: 3mm 0 5mm; padding: 3mm 4mm; border: .3mm dashed #b5b5b5; border-radius: 2mm; font-size: 9.7pt; }
.answers > :last-child { margin-bottom: 0; }
.cover { page: plain; position: relative; width: 210mm; height: 297mm; overflow: hidden; background: #081121; color: #fff; }
.cover-bg { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: center bottom; }
.cover-scrim { position: absolute; inset: 0; background: linear-gradient(180deg, rgba(7,15,30,.92) 0%, rgba(7,15,30,.72) 34%, rgba(7,15,30,.12) 56%, rgba(7,15,30,.28) 74%, rgba(7,15,30,.92) 100%); }
.cover-accent { position: absolute; top: 0; left: 0; right: 0; height: 2.2mm; background: linear-gradient(90deg, #257de0 0%, #00b894 38%, #e0601f 70%, #6a4ce2 100%); }
.cover-inner { position: relative; z-index: 1; height: 100%; padding: 18mm 20mm 16mm; display: flex; flex-direction: column; }
.cover-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14mm; }
.cover-kicker { font-size: 8.5pt; font-weight: 700; letter-spacing: .16em; text-transform: uppercase; color: #8db7e8; }
.cover-badge { font-size: 8.2pt; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: #d9e9fc; background: rgba(37,125,224,.18); border: .3mm solid rgba(114,174,242,.38); border-radius: 99px; padding: 1.4mm 3.6mm; }
.cover-bar { width: 28mm; height: 1.2mm; border-radius: 1mm; background: linear-gradient(90deg, #257de0, #00b894); margin-bottom: 6mm; }
.cover h1 { font-size: 42pt; font-weight: 800; line-height: 1.05; letter-spacing: -.025em; margin: 0 0 6mm; text-shadow: 0 2px 18px rgba(4,10,22,.65); }
.cover .sub { font-size: 13.8pt; line-height: 1.48; color: #cfe0f4; max-width: 134mm; margin: 0; text-shadow: 0 1px 10px rgba(4,10,22,.7); }
.cover-bottom { margin-top: auto; }
.cover-parts { display: grid; grid-template-columns: repeat(4, 1fr); gap: 2.4mm; padding: 4mm 4.5mm; margin-bottom: 5.5mm; background: rgba(8,17,33,.74); border: .3mm solid rgba(132,178,232,.22); border-radius: 3mm; backdrop-filter: blur(8px); }
.cover-part { display: flex; align-items: flex-start; gap: 2mm; }
.cover-dot { width: 2.2mm; height: 2.2mm; border-radius: 50%; margin-top: 1.3mm; flex-shrink: 0; }
.cover-pname { font-size: 8.6pt; font-weight: 700; line-height: 1.25; color: #f2f7fd; }
.cover-pch { font-size: 7.4pt; line-height: 1.3; color: #9db6d4; }
.cover-foot { display: flex; justify-content: space-between; align-items: center; padding-top: 3.8mm; border-top: .25mm solid rgba(160,198,240,.22); font-size: 8.8pt; color: #b7cde6; }
.cover-repo { font: 8.2pt Menlo, "Liberation Mono", monospace; color: #8db7e8; }
.part { page: plain; break-before: page; height: 297mm; padding: 88mm 24mm 24mm; color: #fff; }
.part .num { font-size: 15pt; opacity: .92; margin: 0 0 3mm; }
.part h1 { font-size: 38pt; margin: 0 0 6mm; }
.part .sub { font-size: 15pt; line-height: 1.45; max-width: 140mm; margin-bottom: 14mm; }
.part ol { list-style: none; padding: 0; font-size: 13pt; }
.part li { padding: 2.6mm 0; border-top: .25mm solid rgba(255,255,255,.4); margin: 0; }
.part a { color: #fff; }
.toc { break-before: page; }
.toc .p { font-weight: 700; margin: 2.6mm 0 .4mm; font-size: 11.5pt; break-after: avoid; }
.toc a { display: flex; align-items: baseline; color: #191919; }
.toc .dots { flex: 1; border-bottom: .3mm dotted #a5a5a5; margin: 0 2mm; }
.toc .l1 { padding: 0; }
.start { font-size: 10pt; line-height: 1.45; }
.toc.full .l1 { font-weight: 700; margin-top: 3mm; break-after: avoid; }
.toc.full .l2 { padding-left: 6mm; font-size: 9.6pt; color: #444; line-height: 1.42; }
"""


def toc_line(level: int, text: str, ident: str, numbers: dict[str, int]) -> str:
    return (f'<a class="l{level}" href="#{ident}"><span>{html.escape(text)}</span>'
            f'<span class="dots"></span><span>{numbers.get(ident, "000")}</span></a>')


def book(numbers: dict[str, int]) -> str:
    sections: dict[str, list] = {}
    bodies = {}
    for path in pages_in_order():
        sections[path.stem] = []
        bodies[path.stem] = to_html(path, sections[path.stem])
    files = {int(p.name[:2]): p.stem for p in chapters()}
    month = dt.date.today().strftime("%B %Y")

    short, full, main = [], [], []
    for n, (name, about, first, last, color) in enumerate(PARTS, 1):
        short.append(f'<div class="p">Part {n}: {name}</div>')
        items = []
        for c in range(first, last + 1):
            stem = files[c]
            title = sections[stem][0][1]
            short.append(toc_line(1, title, stem, numbers))
            full.append(toc_line(1, title, stem, numbers))
            full += [toc_line(2, t, i, numbers) for lv, t, i in sections[stem]
                     if lv == 2 and t not in ("Practice", "Check yourself", "Go deeper", "Common mistakes", "In this repository")]
            items.append(f'<li><a href="#{stem}">{html.escape(title)}</a></li>')
        main.append(f'<div class="part" style="background:{color}"><p class="num">Part {n}</p><h1>{name}</h1>'
                    f'<p class="sub">{about}</p><ol>{"".join(items)}</ol></div>')
        main += [f'<section class="chapter">{bodies[files[c]]}</section>' for c in range(first, last + 1)]
    short.append('<div class="p">Reference</div>')
    for a in APPENDIX:
        stem = Path(a).stem
        short.append(toc_line(1, sections[stem][0][1], stem, numbers))
        full.append(toc_line(1, sections[stem][0][1], stem, numbers))
        main.append(f'<section class="chapter">{bodies[stem]}</section>')

    cover_bg = COVER_BG.as_uri()
    diagram_count = sum(body.count("<figure>") for body in bodies.values())
    cover_parts = "".join(
        f'<div class="cover-part"><span class="cover-dot" style="background:{color}"></span>'
        f'<div><div class="cover-pname">{n}. {html.escape(name)}</div>'
        f'<div class="cover-pch">Chapters {first}–{last}</div></div></div>'
        for n, (name, _, first, last, color) in enumerate(PARTS, 1)
    )
    intro = NAV.sub("", (GUIDE / "README.md").read_text(encoding="utf-8"))
    wanted = ["Who this is for", "How to use it", "Shortcuts", "About the facts in this guide"]
    parts = {m[0].split("\n", 1)[0][3:]: m[0] for m in re.finditer(r"^## .*?(?=^## |\Z)", intro, re.S | re.M)}
    with tempfile.NamedTemporaryFile("w", suffix=".md", dir=GUIDE, delete=False, encoding="utf-8") as tmp:
        tmp.write("# How to read this guide\n\n" + "\n".join(parts[w] for w in wanted))
    try:
        start = to_html(Path(tmp.name), []).replace(Path(tmp.name).stem, "start")
    finally:
        Path(tmp.name).unlink()

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{TITLE}</title>
<style>{CSS}{HtmlFormatter(style="friendly").get_style_defs(".code")}.code .highlight{{background:none}} .code .err{{border:0}}</style></head><body>
<div class="cover">
  <img class="cover-bg" src="{cover_bg}" alt="">
  <div class="cover-scrim"></div>
  <div class="cover-accent"></div>
  <div class="cover-inner">
    <div class="cover-top">
      <span class="cover-kicker">Architecture &amp; Operations · Practical Reference</span>
      <span class="cover-badge">{month} Edition</span>
    </div>
    <div class="cover-bar"></div>
    <h1>The AI Platform<br>Engineering Guide</h1>
    <p class="sub">From GPUs to agents: a step-by-step path to run AI models fast, safely, and at a known cost.</p>
    <div class="cover-bottom">
      <div class="cover-parts">{cover_parts}</div>
      <div class="cover-foot">
        <span>{len(chapters())} chapters · {diagram_count} diagrams · runnable Python · interview prep</span>
        <span class="cover-repo">ai-platform-gitops</span>
      </div>
    </div>
  </div>
</div>
<div class="toc" id="contents"><h1>Contents</h1>{"".join(short)}</div>
<section class="chapter start">{start}</section>
<div class="toc full"><h1>Detailed contents</h1>{"".join(full)}</div>
{"".join(main)}</body></html>"""


# ------------------------------------------------------------------------- PDF
def write_pdf() -> None:
    from playwright.sync_api import sync_playwright
    from pypdf import PdfReader, PdfWriter

    with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page()
        source, draft = Path(folder, "book.html"), Path(folder, "book.pdf")

        def render(numbers: dict[str, int]) -> dict[str, int]:
            source.write_text(book(numbers), encoding="utf-8")
            page.goto(source.as_uri(), wait_until="load")
            page.pdf(path=str(draft), prefer_css_page_size=True, print_background=True, outline=True, tagged=True)
            reader = PdfReader(draft)
            return {k.lstrip("/"): reader.get_destination_page_number(d) + 1 for k, d in reader.named_destinations.items()}

        numbers = render({})
        for _ in range(3):  # numbers can move a page if the contents list changes
            again = render(numbers)
            if again == numbers:
                break
            numbers = again
        else:
            raise SystemExit("Page numbers did not become stable")
        browser.close()

        writer = PdfWriter(clone_from=str(draft))
        writer.add_metadata({"/Title": TITLE, "/Subject": "A step-by-step path to AI platform engineering",
                             "/Keywords": "AI platform, LLM inference, GPU, Kubernetes, RAG, agents, MLOps"})
        writer.compress_identical_objects()
        writer.page_mode = "/UseOutlines"
        writer.write(PDF)
        print(f"{PDF.relative_to(ROOT)}: {len(writer.pages)} pages, {PDF.stat().st_size / 1e6:.1f} MB")


def main() -> None:
    only_check = "--check" in sys.argv
    order = pages_in_order()
    stale = []
    for i, path in enumerate(order):
        new = with_navigation(path, order[i - 1] if i else None, order[i + 1] if i + 1 < len(order) else None)
        if new != path.read_text(encoding="utf-8"):
            stale.append(path.name)
            if not only_check:
                path.write_text(new, encoding="utf-8")
    errors = check() + ([f"old navigation in {s}" for s in stale] if only_check else [])
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"{len(order) + 1} pages checked, no broken links")
    if not only_check:
        write_pdf()


if __name__ == "__main__":
    main()
