#!/usr/bin/env python3
"""Site rules that must keep holding. Run via ./scripts/check.sh (repo root as cwd).

- every page carries the noindex robots meta tag, a <title> and a viewport tag
- robots.txt keeps the site hidden (Disallow: /)
- every local href/src/url() points at a file that exists (and is in the deploy set)
- every <img> has alt text
- size limits on images, media and pages
- the deploy set (_site/, built by build.sh) holds only site files
"""
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote

ROOT = Path.cwd()
SITE = ROOT / "_site"
LIMITS = {  # bytes
    "images": 600 * 1024,
    "media/*.mp4": 10 * 1024 * 1024,
    "media/*.jpg": 300 * 1024,
    "page": 200 * 1024,
}
ROBOTS_META = "noindex, nofollow, noarchive"
DEPLOY_OK = re.compile(r"^(?:[a-z0-9-]+\.html|CNAME|robots\.txt|favicon\.(?:ico|svg|png)|apple-touch-icon\.png"
                       r"|(?:css|js|images|media)/[A-Za-z0-9._-]+)$")

errors = []


def err(msg):
    errors.append(msg)


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs, self.robots, self.title, self.viewport, self.ids = [], None, False, False, set()
        self.img_no_alt, self.in_title, self.inline_style = [], False, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        for key in ("href", "src", "poster"):
            if a.get(key):
                self.refs.append((tag, a[key]))
        if tag == "meta" and a.get("name") == "robots":
            self.robots = a.get("content")
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = True
        if tag == "title":
            self.in_title = True
        if tag == "style":
            self.inline_style = True
        if tag == "img" and not (a.get("alt") or "").strip() and a.get("id") != "lightboxImg":
            self.img_no_alt.append(a.get("src"))

    def handle_data(self, data):
        if self.in_title and data.strip():
            self.title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False


def local_target(ref, base):
    u = urlparse(ref)
    if u.scheme or ref.startswith("//") or ref.startswith(("mailto:", "tel:")):
        return None, u.fragment
    path = unquote(u.path)
    if not path:
        return base, u.fragment  # same-page anchor
    p = (ROOT / path.lstrip("/")) if path.startswith("/") else (base.parent / path)
    if p.is_dir() or path.endswith("/"):
        p = p / "index.html"
    return p.resolve(), u.fragment


pages = sorted(ROOT.glob("*.html"))
if not pages:
    err("no HTML pages found")
parsed = {}
for page in pages:
    p = Page()
    p.feed(page.read_text(encoding="utf-8"))
    parsed[page.resolve()] = p
    rel = page.name
    if p.robots != ROBOTS_META:
        err(f"{rel}: robots meta must be '{ROBOTS_META}' (site stays hidden), found {p.robots!r}")
    if not p.title:
        err(f"{rel}: missing <title>")
    if not p.viewport:
        err(f"{rel}: missing viewport meta")
    if p.inline_style:
        err(f"{rel}: inline <style> block: shared styles go in css/site.css")
    if "css/site.css" not in [r for t, r in p.refs if t == "link"]:
        err(f"{rel}: must link css/site.css")
    for src in p.img_no_alt:
        err(f"{rel}: <img src={src!r}> has no alt text")
    if page.stat().st_size > LIMITS["page"]:
        err(f"{rel}: page over {LIMITS['page'] // 1024} KB")

for page, p in parsed.items():
    for tag, ref in p.refs:
        target, frag = local_target(ref, page)
        if target is None:
            continue
        if not target.exists():
            err(f"{page.name}: <{tag}> -> {ref!r}: file not found")
            continue
        if frag and target in parsed and frag not in parsed[target].ids:
            err(f"{page.name}: {ref!r}: no element with id '{frag}'")

for css in ROOT.glob("css/*.css"):
    for ref in re.findall(r"url\(\s*['\"]?([^'\")]+)", css.read_text(encoding="utf-8")):
        if ref.startswith(("data:", "http:", "https:", "#")):
            continue
        if not (css.parent / ref).exists():
            err(f"{css.relative_to(ROOT)}: url({ref}) not found")

robots = (ROOT / "robots.txt").read_text() if (ROOT / "robots.txt").exists() else ""
if not re.search(r"(?im)^\s*Disallow:\s*/\s*$", robots):
    err("robots.txt must keep 'Disallow: /' (site stays hidden)")
if not (ROOT / "CNAME").exists() or (ROOT / "CNAME").read_text().strip() != "aleksitepponen.com":
    err("CNAME must contain aleksitepponen.com")

for f in sorted((ROOT / "images").glob("*")):
    if f.stat().st_size > LIMITS["images"]:
        err(f"images/{f.name}: {f.stat().st_size // 1024} KB, limit {LIMITS['images'] // 1024} KB")
for pattern in ("media/*.mp4", "media/*.jpg"):
    for f in sorted(ROOT.glob(pattern)):
        if f.stat().st_size > LIMITS[pattern]:
            err(f"{f.relative_to(ROOT)}: {f.stat().st_size // 1024} KB, limit {LIMITS[pattern] // 1024} KB")

if SITE.is_dir():
    for f in sorted(SITE.rglob("*")):
        if f.is_file():
            rel = f.relative_to(SITE).as_posix()
            if not DEPLOY_OK.match(rel):
                err(f"_site/{rel}: not a site file, must not be deployed")
    for page in pages:
        if not (SITE / page.name).exists():
            err(f"_site/{page.name}: page missing from deploy set (update build.sh)")
else:
    err("_site/ missing: run ./scripts/build.sh first")

if errors:
    print("check_site: FAILED", file=sys.stderr)
    for e in errors:
        print("  ✗ " + e, file=sys.stderr)
    sys.exit(1)
print(f"check_site: ok ({len(pages)} page(s), {sum(len(p.refs) for p in parsed.values())} refs)")
