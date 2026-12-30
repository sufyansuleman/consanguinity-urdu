"""Quarto renders next to the .qmd files and then moves the result to _book/.
That removes the pages of the website kept at the same places.
Save them before a render and put them back after it."""
import shutil
import sys
from pathlib import Path

STORE = Path(".quarto/old-pages")
PAGES = ["index.html", "search.json", *(f"chapters/chapter-{n:02}.html" for n in range(1, 13))]
LIBS = "site_libs"

if sys.argv[1] == "save":
    shutil.rmtree(STORE, ignore_errors=True)
    for name in PAGES:
        if Path(name).exists():
            (STORE / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(name, STORE / name)
    if Path(LIBS).exists():
        shutil.copytree(LIBS, STORE / LIBS)
else:
    for name in PAGES:
        if (STORE / name).exists():
            shutil.copyfile(STORE / name, name)
    if (STORE / LIBS).exists():
        shutil.rmtree(LIBS, ignore_errors=True)
        shutil.copytree(STORE / LIBS, LIBS)
    shutil.rmtree(STORE, ignore_errors=True)
