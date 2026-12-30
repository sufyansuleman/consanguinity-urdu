"""Make _book/consanguinity-urdu.pdf from the rendered pages.

All chapters are joined into one HTML document and printed by headless
Chrome or Edge, twice: the first pass finds the page where each chapter
starts, the second writes those numbers into the contents page.
"""
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pymupdf
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "_book"
WORK = ROOT / "_out"
PDF = BOOK / "consanguinity-urdu.pdf"

# Boxes and figures shorter than this share of a page stay on one page.
FIT_SCRIPT = """
document.fonts.ready.then(function () {
  var page = (210 - 14 - 15 - 6) * 96 / 25.4;
  var blocks = document.querySelectorAll('figure, .box, .remember, .ill, .case, .slips, .signs, .count');
  blocks.forEach(function (el) {
    el.style.breakInside = el.offsetHeight < (el.tagName === 'FIGURE' ? 0.65 : 0.45) * page ? 'avoid' : 'auto';
  });
  // Paragraphs of up to three lines are not split, so no single word is left on the next page.
  document.querySelectorAll('.chapter p').forEach(function (el) {
    if (el.offsetHeight < 3.5 * parseFloat(getComputedStyle(el).lineHeight)) el.style.breakInside = 'avoid';
  });
});
"""


def browser():
    names = [os.environ.get("BOOK_BROWSER"),
             "C:/Program Files/Google/Chrome/Application/chrome.exe",
             "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
             shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("microsoft-edge")]
    for name in names:
        if name and Path(name).exists():
            return name
    sys.exit("build-pdf: no Chrome or Edge found; set BOOK_BROWSER")


def read(path):
    return BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")


def raw_main(path):
    """The page body without title block and navigation."""
    main = read(path).main
    for node in main.select("#title-block-header, nav, script, a.anchorjs-link"):
        node.decompose()
    return main


def chapter(path, key):
    title = read(path).select_one("h1.title").get_text(" ", strip=True)
    main = raw_main(path)
    ids = {t["id"] for t in main.find_all(id=True)}
    for tag in main.find_all(True):
        if tag.get("id"):
            tag["id"] = f"{key}-{tag['id']}"
        href = tag.get("href")
        if href:
            other = re.search(r"chapter-(\d\d)\.html", href)
            if other:
                tag["href"] = f"#c{other[1]}"
            elif href.startswith("#") and href[1:] in ids:
                tag["href"] = f"#{key}-{href[1:]}"
        for name, value in list(tag.attrs.items()):
            if isinstance(value, str) and "url(#" in value:
                tag[name] = value.replace("url(#", f"url(#{key}-")
    # html.parser lowercases SVG names such as viewBox, so put them back.
    body = main.decode_contents()
    for low, right in (("viewbox", "viewBox"), ("patternunits", "patternUnits"),
                       ("patterntransform", "patternTransform"), ("preserveaspectratio", "preserveAspectRatio")):
        body = body.replace(f" {low}=", f" {right}=")
    return title, body


def css_string(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def document(front, chapters, numbers):
    e = html.escape
    heads = "".join(
        f"@page {key} {{ @top-center {{ content: {css_string(title)}; font: 8.5pt 'Book Nastaliq'; color: #5d676e; }} }}"
        f".{key} {{ page: {key}; }}\n" for key, title, _ in chapters)
    toc = "".join(
        f'<li><a href="#{key}"><span>{e(title)}</span><span>{numbers.get(key, "00")}</span></a></li>'
        for key, title, _ in chapters)
    text = "".join(
        f'<section class="chapter {key}" id="{key}"><h1>{e(title)}</h1>{body}</section>\n'
        for key, title, body in chapters)
    return f"""<!DOCTYPE html>
<html lang="ur" dir="rtl">
<head>
<meta charset="utf-8">
<title>{e(front['title'])}</title>
<link rel="stylesheet" href="../assets/print.css">
<style>{heads}</style>
</head>
<body>
<div class="picture"></div>
<div class="cover">
{front['lettering']}
<p class="subtitle">{e(front['subtitle'])}</p>
<p class="author">{e(front['name'])}</p>
<p class="latin" dir="ltr">{e(front['author'])}</p>
<p class="date">{e(front['date'])}</p>
</div>
<div class="about">{front['about']}</div>
<div class="terms">{front['terms']}</div>
<div class="contents">
<h1>{e(front['contents'])}</h1>
<ol>{toc}</ol>
</div>
{text}<script>{FIT_SCRIPT}</script>
</body>
</html>
"""


def print_pdf(source, target):
    target.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        subprocess.run(
            [browser(), "--headless", "--disable-gpu", f"--user-data-dir={profile}",
             "--no-first-run", "--no-pdf-header-footer", "--allow-file-access-from-files",
             "--virtual-time-budget=20000", f"--print-to-pdf={target}", source.as_uri()],
            check=True, capture_output=True, timeout=180)
    if not target.exists():
        sys.exit("build-pdf: the browser wrote no PDF")


def chapter_pages(pdf, count):
    """Page where each chapter starts, read from the links on the contents pages."""
    found = []
    for page in pdf:
        links = [l for l in page.get_links() if l["kind"] in (pymupdf.LINK_GOTO, pymupdf.LINK_NAMED)]
        for link in sorted(links, key=lambda l: l["from"].y0):
            target = int(link["page"]) + 1
            if not found or target != found[-1]:
                found.append(target)
        if len(found) >= count:
            return found[:count]
    sys.exit(f"build-pdf: found {len(found)} of {count} chapters in the contents")


def main():
    # In a render of single files the other pages may be old or missing.
    if "QUARTO_PROJECT_OUTPUT_DIR" in os.environ and os.environ.get("QUARTO_PROJECT_RENDER_ALL") != "1":
        return
    index = read(BOOK / "index.html")
    front = {
        "title": index.select_one("h1.title").get_text(strip=True),
        "subtitle": index.select_one(".subtitle").get_text(strip=True),
        "author": "Sufyan Suleman",
        "name": index.select_one(".quarto-title-meta-contents p").get_text(strip=True),
        "date": index.select(".draft p")[-1].get_text(strip=True),
        "lettering": (ROOT / "assets/cover/title.svg").read_text(encoding="utf-8"),
        "contents": "فہرست",
    }
    for name, place in (("terms", ".terms"), ("about", ".about-cover")):
        front[name] = "".join(f"<{t.name}>{html.escape(t.get_text(' ', strip=True))}</{t.name}>"
                              for block in index.select(place) for t in block.find_all(["h2", "p"]))
    chapters = []
    for path in sorted((BOOK / "chapters").glob("chapter-*.html")):
        key = "c" + path.stem[-2:]
        chapters.append((key, *chapter(path, key)))

    WORK.mkdir(exist_ok=True)
    source, draft = WORK / "book-print.html", WORK / "draft.pdf"
    numbers = {}
    for _ in range(2):
        source.write_text(document(front, chapters, numbers), encoding="utf-8")
        print_pdf(source, draft)
        with pymupdf.open(draft) as pdf:
            starts = chapter_pages(pdf, len(chapters))
        numbers = {key: page for (key, _, _), page in zip(chapters, starts)}
    source.write_text(document(front, chapters, numbers), encoding="utf-8")
    print_pdf(source, draft)

    with pymupdf.open(draft) as pdf:
        if chapter_pages(pdf, len(chapters)) != list(numbers.values()):
            sys.exit("build-pdf: page numbers in the contents did not settle")
        pdf[0].insert_image(pdf[0].rect, filename=ROOT / "assets/cover/cover-a5.jpg", keep_proportion=False)
        pdf.set_toc([[1, title, numbers[key]] for key, title, _ in chapters])
        pdf.set_metadata({"title": front["title"], "author": front["author"], "creator": "", "producer": "",
                          "creationDate": "", "modDate": ""})
        pdf.del_xml_metadata()
        data = pdf.tobytes(garbage=4, deflate=True, no_new_id=True)
        # Blank the writer's comment in the file header. Same length, so offsets still hold.
        data = re.sub(rb"% Written by [^\n]*", lambda m: b"%" + b" " * (len(m[0]) - 1), data, count=1)
        PDF.write_bytes(data)
        print(f"build-pdf: {PDF.name}, {pdf.page_count} pages, {PDF.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
