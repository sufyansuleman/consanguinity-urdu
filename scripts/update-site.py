"""Copy the finished book from _book/ to the places the website is served from.

Run it after `quarto render` and before a commit that should change the website.
"""
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "_book"

for name in ("index.html", "search.json", "consanguinity-urdu.pdf"):
    shutil.copyfile(BOOK / name, ROOT / name)
for page in (BOOK / "chapters").glob("*.html"):
    shutil.copyfile(page, ROOT / "chapters" / page.name)

shutil.rmtree(ROOT / "site_libs", ignore_errors=True)
shutil.copytree(BOOK / "site_libs", ROOT / "site_libs")
# The icon list has about 2,000 icons. Keep only the ones the pages use.
icons = ROOT / "site_libs/bootstrap/bootstrap-icons.css"
used = set()
for f in [*BOOK.rglob("*.html"), *BOOK.rglob("*.js"), *BOOK.rglob("*.min.css")]:
    used |= set(re.findall(r"bi-[a-z0-9-]+", f.read_text(encoding="utf-8")))
rules = icons.read_text(encoding="utf-8").splitlines(keepends=True)
icons.write_text("".join(r for r in rules if not (m := re.match(r"\.(bi-[a-z0-9-]+)::before", r)) or m[1] in used),
                 encoding="utf-8", newline="\n")
(ROOT / ".nojekyll").touch()
print("update-site: done")
