#!/usr/bin/env python3
"""Site rules that must keep holding. Run via ./scripts/check.sh after build.sh (repo root as cwd).

- every page carries exactly one noindex robots meta tag, a <title> and a viewport tag
- robots.txt is exactly the agreed file: preview bots allowed, everything else disallowed
- every local href/src/poster/url() resolves to a file inside the deploy set (_site/), not just the repo
- every <img> has alt text
- size limits on images, media and pages
- published photos carry no EXIF/XMP/IPTC metadata (GPS, device, owner)
- the deploy set holds only allow-listed site files (by path and extension), no symlinks
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote

ROOT = Path.cwd()
SITE = (ROOT / "_site").resolve()
KB, MB = 1024, 1024 * 1024
LIMITS = [  # (glob in _site, bytes)
    ("images/*", 400 * KB),
    ("media/*.mp4", 10 * MB),
    ("media/*", 2 * MB),
    ("*.html", 200 * KB),
    ("css/*", 100 * KB),
    ("js/*", 50 * KB),
]
BASE_URL = "https://aleksitepponen.com/"
ROBOTS_META = "noindex, nofollow, noarchive"
ROBOTS_TXT = ("# Hidden from search engines (every page is also noindex).\n"
              "# Link-preview bots may read pages so shared links show the preview card.\n"
              "User-agent: LinkedInBot\nAllow: /\n\nUser-agent: Slackbot\nAllow: /\n\n"
              "User-agent: Twitterbot\nAllow: /\n\nUser-agent: *\nDisallow: /")
# Keep in step with scripts/build.sh.
DEPLOY_OK = re.compile(
    r"^(?:[a-z0-9-]+\.html|CNAME|robots\.txt|favicon\.(?:ico|svg|png)|apple-touch-icon\.png"
    r"|css/[a-z0-9._-]+\.css"
    r"|js/[a-z0-9._-]+\.js"
    r"|images/[a-z0-9._-]+\.(?:jpg|jpeg|png|webp|svg)"
    r"|media/[a-z0-9._-]+\.(?:mp4|webm|jpg|jpeg|png|webp|vtt))$")

errors = []


def err(msg):
    errors.append(msg)


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs, self.robots, self.ids, self.img_no_alt, self.og = [], [], set(), [], {}
        self.stylesheets, self.scripts, self.og_dupes = [], [], []
        self.title = self.viewport = self.in_title = self.inline_style = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if (tag == "link" and "stylesheet" in (a.get("rel") or "").lower().split() and a.get("href")
                and (a.get("media") or "all").lower() in ("all", "screen") and "disabled" not in a):
            self.stylesheets.append(a["href"])
        if (tag == "script" and a.get("src") and "nomodule" not in a
                and (a.get("type") or "text/javascript").lower() in ("text/javascript", "module")):
            self.scripts.append(a["src"])
        if "id" in a:
            self.ids.add(a["id"])
        for key in ("href", "src", "poster"):
            if a.get(key):
                self.refs.append((tag, a[key]))
        if tag == "meta" and (a.get("name") or "").lower() in ("robots", "googlebot"):
            self.robots.append(a.get("content"))
        prop = a.get("property") or ""
        if tag == "meta" and prop.startswith("og:"):
            if prop in self.og:
                self.og_dupes.append(prop)
            self.og[prop] = a.get("content") or ""
            if prop == "og:image" and self.og[prop].startswith(BASE_URL):
                self.refs.append(("meta", "/" + self.og[prop][len(BASE_URL):]))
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


def resolve(ref, base):
    """Where a local reference lands in the deploy set. None = external/not a file link."""
    if ref.startswith(("mailto:", "tel:", "data:", "//")) or urlparse(ref).scheme:
        return None, ""
    u = urlparse(ref)
    path = unquote(u.path)
    if not path:
        return base, u.fragment  # same-page anchor
    target = (SITE / path.lstrip("/")) if path.startswith("/") else (base.parent / path)
    if path.endswith("/") or target.is_dir():
        target = target / "index.html"
    return target.resolve(), u.fragment


if not SITE.is_dir():
    print("check_site: _site/ missing, run ./scripts/build.sh first", file=sys.stderr)
    sys.exit(1)

# 1. deploy set: allow-listed files only, every repo page included
for f in sorted(SITE.rglob("*")):
    rel = f.relative_to(SITE).as_posix()
    if f.is_symlink():
        err(f"_site/{rel}: symlink, must not be deployed")
    elif f.is_file() and not DEPLOY_OK.match(rel):
        err(f"_site/{rel}: not an allowed site file (lowercase name, allowed folder + extension), must not be deployed")
pages_src = sorted(ROOT.glob("*.html"))
for page in pages_src:
    if not (SITE / page.name).exists():
        err(f"_site/{page.name}: page missing from deploy set (update build.sh)")

# 2. pages, checked as deployed
pages = sorted(SITE.glob("*.html"))
if not pages:
    err("no HTML pages in _site/")
parsed = {}
for page in pages:
    p = Page()
    p.feed(page.read_text(encoding="utf-8"))
    parsed[page.resolve()] = p
    if p.robots != [ROBOTS_META]:
        err(f"{page.name}: needs exactly one robots meta '{ROBOTS_META}' (site stays hidden), found {p.robots}")
    if not p.title:
        err(f"{page.name}: missing <title>")
    if page.name != "404.html":
        for prop in ("og:title", "og:description", "og:image", "og:url"):
            if not p.og.get(prop):
                err(f"{page.name}: missing {prop} (link previews)")
        own_url = BASE_URL + ("" if page.name == "index.html" else page.name)
        if p.og.get("og:url") and p.og["og:url"] != own_url:
            err(f"{page.name}: og:url must be this page's own URL {own_url}, found {p.og['og:url']!r}")
        for prop in sorted(set(p.og_dupes)):
            err(f"{page.name}: {prop} appears more than once (crawlers take the first)")
        if p.og.get("og:image") and not re.fullmatch(re.escape(BASE_URL) + r"images/[a-z0-9._-]+\.(?:jpg|png|webp)", p.og["og:image"]):
            err(f"{page.name}: og:image must be {BASE_URL}images/<name>.jpg|png|webp")
        elif p.og.get("og:image") and not p.og["og:image"].startswith(BASE_URL):
            err(f"{page.name}: og:image must be an absolute {BASE_URL} URL (checked against the deploy set)")
    if not p.viewport:
        err(f"{page.name}: missing viewport meta")
    if p.inline_style:
        err(f"{page.name}: inline <style> block: shared styles go in css/site.css")
    if SITE / "css" / "site.css" not in [resolve(h, page)[0] for h in p.stylesheets]:
        err(f"{page.name}: must link css/site.css as rel=stylesheet")
    if "lightbox" in p.ids and SITE / "js" / "site.js" not in [resolve(h, page)[0] for h in p.scripts]:
        err(f"{page.name}: has a lightbox but doesn't load js/site.js")
    for src in p.img_no_alt:
        err(f"{page.name}: <img src={src!r}> has no alt text")

# 3. every local reference resolves inside the deploy set
for page, p in parsed.items():
    for tag, ref in p.refs:
        target, frag = resolve(ref, page)
        if target is None:
            continue
        if SITE not in target.parents and target != SITE:
            err(f"{page.name}: <{tag}> -> {ref!r} points outside the site")
        elif not target.is_file():
            err(f"{page.name}: <{tag}> -> {ref!r}: not in the deploy set (404 on the live site)")
        elif frag and target in parsed and frag not in parsed[target].ids:
            err(f"{page.name}: {ref!r}: no element with id '{frag}'")

for css in sorted(SITE.glob("css/*.css")):
    for ref in re.findall(r"url\(\s*['\"]?([^'\")]+)", css.read_text(encoding="utf-8")):
        target, _ = resolve(ref.strip(), css)
        if target is not None and (SITE not in target.parents or not target.is_file()):
            err(f"css/{css.name}: url({ref}) not in the deploy set")

# 4. hidden from search, right domain
robots = (SITE / "robots.txt").read_text() if (SITE / "robots.txt").exists() else ""
if robots.strip() != ROBOTS_TXT:
    err(f"robots.txt must be exactly {ROBOTS_TXT!r} (site stays hidden)")
cname = SITE / "CNAME"
if not cname.exists() or cname.read_text().strip() != "aleksitepponen.com":
    err("CNAME must contain aleksitepponen.com")

# 5. sizes (first matching rule wins)
for f in sorted(SITE.rglob("*")):
    if not f.is_file():
        continue
    rel = f.relative_to(SITE)
    for pattern, limit in LIMITS:
        if rel.match(pattern):
            if f.stat().st_size > limit:
                err(f"{rel}: {f.stat().st_size // KB} KB, limit {limit // KB} KB")
            break

# 6. no photo metadata (EXIF/XMP/IPTC can carry GPS position, device and owner details).
# Walks the container structure of the whole file, not a byte window.
def photo_metadata(data):
    found = []
    if data[:2] == b"\xff\xd8":  # JPEG: segments until start-of-scan
        i, reached_scan = 2, False
        while i + 4 <= len(data) and data[i] == 0xFF:
            while i + 1 < len(data) and data[i + 1] == 0xFF:  # fill bytes before a marker are legal
                i += 1
            marker, size = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
            if marker == 0xDA:
                reached_scan = True
                break
            body = data[i + 4:i + 2 + size]
            if marker == 0xE1 and body.startswith(b"Exif\x00"):
                found.append("EXIF")
            elif marker == 0xE1 and b"ns.adobe.com/xap" in body[:64]:
                found.append("XMP")
            elif marker == 0xED:
                found.append("IPTC/Photoshop")
            i += 2 + size
        if not reached_scan:
            found.append("unparseable JPEG header (could hide metadata)")
    elif data[:8] == b"\x89PNG\r\n\x1a\n":  # PNG: chunks
        i = 8
        while i + 8 <= len(data):
            size, kind = int.from_bytes(data[i:i + 4], "big"), data[i + 4:i + 8]
            body = data[i + 8:i + 8 + size]
            if kind == b"IEND":
                break
            if kind == b"eXIf":
                found.append("EXIF")
            elif kind in (b"iTXt", b"tEXt", b"zTXt") and body.split(b"\x00", 1)[0] in (b"XML:com.adobe.xmp", b"Raw profile type exif", b"Raw profile type xmp", b"Raw profile type iptc"):
                found.append("XMP/EXIF text")
            i += 12 + size
        else:
            found.append("PNG without IEND (could hide metadata)")
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":  # WebP: RIFF chunks
        i = 12
        while i + 8 <= len(data):
            kind, size = data[i:i + 4], int.from_bytes(data[i + 4:i + 8], "little")
            if kind in (b"EXIF", b"XMP "):
                found.append(kind.decode().strip())
            i += 8 + size + (size & 1)
    return found


for f in sorted(SITE.rglob("*")):
    if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
        meta = photo_metadata(f.read_bytes())
        if meta:
            err(f"{f.relative_to(SITE)}: contains {', '.join(sorted(set(meta)))} metadata, strip it before publishing")

# 6b. HTML entities that lost their "&" (a botched find/replace) show up as text like "rsquo;"
ENTITY_NAMES = "rsquo|lsquo|rdquo|ldquo|nbsp|mdash|ndash|middot|hellip|euro|oslash|auml"  # not words that end prose
for f in sorted(SITE.glob("*.html")):
    for m in re.finditer(rf"(?<!&)({ENTITY_NAMES});", f.read_text(encoding="utf-8")):
        err(f"{f.name}: '{m.group(0)}' without '&' (broken entity)")

# 6a. no leftover merge conflicts in anything published as text
for f in sorted(SITE.rglob("*")):
    if f.suffix in (".html", ".css", ".js", ".txt") and re.search(r"(?m)^(<{7}|>{7}|={7})( |$)", f.read_text(encoding="utf-8")):
        err(f"{f.relative_to(SITE)}: git conflict marker left in the file")

if errors:
    print("check_site: FAILED", file=sys.stderr)
    for e in errors:
        print("  ✗ " + e, file=sys.stderr)
    sys.exit(1)
print(f"check_site: ok ({len(pages)} page(s), {sum(len(p.refs) for p in parsed.values())} refs)")
