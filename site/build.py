"""Builds the Pages site into the folder given as the first argument (default `_site`).

    python3 site/build.py _site

The main page is README.md, rendered with markdown-it-py (`pip install markdown-it-py pyyaml`) and wrapped in site/template.html. It
follows CommonMark, as GitHub does, so a list straight after a line of text is still a list, and raw HTML in the README, such
as an <img>, is passed through as written. (GitHub's own Markdown service is not used: it rewrites image addresses to signed
ones that expire.) The API reference (site/reference/) is a Redoc page, and the spec files are copied in
untouched, so the spec stays in spec/ and the published copy can't go stale.
"""

import json
import re
import shutil
import sys
from pathlib import Path

import yaml
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]


def render(text: str) -> str:
    return MarkdownIt("commonmark").enable(["table", "strikethrough"]).render(text)


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "_site")
    shutil.rmtree(out, ignore_errors=True)
    (out / "spec").mkdir(parents=True)
    shutil.copytree(ROOT / "site" / "reference", out / "reference")
    yaml.safe_load((ROOT / "spec" / "openapi.yaml").read_text())  # a spec that isn't valid YAML must not be published
    for name in ("server-info.schema.json", "rules.schema.json"):
        json.loads((ROOT / "spec" / name).read_text())
    for name in ("openapi.yaml", "server-info.schema.json", "rules.schema.json"):
        shutil.copy(ROOT / "spec" / name, out / "spec" / name)

    readme = (ROOT / "README.md").read_text()
    heading = re.search(r"^#\s+(.+)$", readme, re.M)
    title = heading.group(1).strip() if heading else "Heart API"
    page = (ROOT / "site" / "template.html").read_text()
    page = page.replace("{{title}}", title.replace("<", "&lt;")).replace("{{content}}", render(readme))
    (out / "index.html").write_text(page)
    (out / ".nojekyll").touch()
    print(f"built {out}: {sum(1 for p in out.rglob('*') if p.is_file())} files, main page from README.md ({title!r})")


if __name__ == "__main__":
    main()
