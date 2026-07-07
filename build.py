#!/usr/bin/env python3
"""Build index.html from content/index.md. Python 3 stdlib only.

Usage:
    python3 build.py          build and write index.html
    python3 build.py --check  build in memory and verify links, files, and output

Content format (content/index.md):
    A `---`-delimited header of `key: value` lines, then a markdown body.
    Header keys: name (required), description (required), title, photo,
    photo_alt, email, and repeatable `link: Label | URL` entries.
    Body supports: ## and ### headings, flat `- ` bullet lists (indented
    continuation lines allowed), paragraphs, [text](url), **bold**, *italic*,
    and hard line breaks (two trailing spaces). Raw HTML is rejected.
    The list under `## Publications` is styled specially (venue pills).
"""

import argparse
import datetime
import html
import re
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content" / "index.md"
OUTPUT = ROOT / "index.html"

KNOWN_KEYS = {"name", "title", "description", "photo", "photo_alt", "email", "link"}
REQUIRED_KEYS = ("name", "description")

LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
EM_RE = re.compile(r"\*([^*]+)\*")
HEADING_RE = re.compile(r"(#+)\s+(.*)")
BULLET_RE = re.compile(r"[-*]\s+(.*)")
RAW_HTML_RE = re.compile(r"</?[A-Za-z]")


def die(msg, lineno=None):
    loc = f"content/index.md:{lineno}: " if lineno else "content/index.md: "
    sys.exit(f"error: {loc}{msg}")


def warn(msg, lineno):
    print(f"warning: content/index.md:{lineno}: {msg}", file=sys.stderr)


def parse(text):
    """Split the source into (meta dict, body lines, first body line number)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        die("file must start with a '---' header block", 1)
    meta = {"links": []}
    i = 1
    while i < len(lines):
        line = lines[i]
        if line.strip() == "---":
            i += 1
            break
        if line.strip():
            key, sep, value = line.partition(":")
            key, value = key.strip(), value.strip()
            if not sep or not value:
                die(f"malformed header line {line.strip()!r}", i + 1)
            if key not in KNOWN_KEYS:
                die(f"unknown header key {key!r} (allowed: {', '.join(sorted(KNOWN_KEYS))})", i + 1)
            if key == "link":
                label, sep2, url = value.partition("|")
                if not sep2 or not label.strip() or not url.strip():
                    die("link value must be 'Label | URL'", i + 1)
                meta["links"].append((label.strip(), url.strip()))
            elif key in meta:
                die(f"duplicate header key {key!r}", i + 1)
            else:
                meta[key] = value
        i += 1
    else:
        die("header block is not closed with a second '---'")
    for key in REQUIRED_KEYS:
        if key not in meta:
            die(f"missing required header key {key!r}")
    return meta, lines[i:], i + 1


def render_inline(text, lineno):
    """Markdown inline subset -> HTML. Links are tokenized first, then
    everything else is escaped, so generated tags never collide with
    emphasis parsing."""
    links = []

    def take_link(m):
        label = html.escape(m.group(1), quote=False)
        url = html.escape(m.group(2), quote=True)
        links.append(f'<a href="{url}">{label}</a>')
        return f"\x00{len(links) - 1}\x01"

    s = LINK_RE.sub(take_link, text)
    s = html.escape(s, quote=False)
    s = BOLD_RE.sub(r"<strong>\1</strong>", s)
    s = EM_RE.sub(r"<em>\1</em>", s)
    if "*" in s:
        warn("possibly unbalanced '*' emphasis, left as literal text", lineno)
    if re.search(r"\[[^\]]*\]\(", s):
        warn("text looks like an unrendered [text](url) link", lineno)
    for n, tag in enumerate(links):
        s = s.replace(f"\x00{n}\x01", tag)
    return s


def join_group(group):
    """Render a paragraph or list item given as [(raw line, lineno), ...].
    A line ending in two spaces produces a <br> before the next line."""
    rendered = [(render_inline(text.strip(), lineno), text.endswith("  "))
                for text, lineno in group]
    parts = []
    for n, (chunk, hard_break) in enumerate(rendered):
        parts.append(chunk)
        if n < len(rendered) - 1:
            parts.append("<br>\n" if hard_break else "\n")
    return "".join(parts)


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"


def render_body(body_lines, first_lineno):
    out = []
    section = None
    para = []   # [(raw line, lineno), ...]
    items = []  # [[(raw line, lineno), ...], ...]
    in_list = False

    def flush_para():
        nonlocal para
        if para:
            out.append(f"<p>{join_group(para)}</p>")
            para = []

    def flush_list():
        nonlocal items, in_list
        if in_list:
            cls = ' class="pubs"' if section in ("publications", "open-source") else ""
            lis = "\n".join(f"<li>{join_group(item)}</li>" for item in items)
            out.append(f"<ul{cls}>\n{lis}\n</ul>")
            items = []
            in_list = False

    for offset, line in enumerate(body_lines):
        lineno = first_lineno + offset
        if RAW_HTML_RE.search(line):
            die("raw HTML is not supported; use markdown instead", lineno)
        stripped = line.strip()
        if not stripped:
            flush_para()  # blank lines may separate list items, so lists stay open
            continue
        m = HEADING_RE.match(line)
        if m:
            flush_para()
            flush_list()
            level = len(m.group(1))
            if level not in (2, 3):
                die("only ## and ### headings are supported", lineno)
            text = m.group(2).strip()
            if level == 2:
                section = slugify(text)
                out.append(f'<h2 id="{section}">{render_inline(text, lineno)}</h2>')
            else:
                out.append(f"<h3>{render_inline(text, lineno)}</h3>")
            continue
        m = BULLET_RE.match(line)
        if m:
            flush_para()
            in_list = True
            items.append([(m.group(1), lineno)])
            continue
        if line[0] in (" ", "\t"):
            if not in_list:
                die("indented line outside a list", lineno)
            if re.match(r"\s+[-*]\s", line):
                die("nested lists are not supported", lineno)
            items[-1].append((line, lineno))
            continue
        flush_list()
        para.append((line, lineno))
    flush_para()
    flush_list()
    return "\n\n".join(out)


PAGE = string.Template("""\
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$title</title>
<meta name="description" content="$description">
<link rel="icon" href="data:,">
<style>
  :root {
    color-scheme: light dark;
    --bg: #ffffff;
    --text: #1c1e24;
    --muted: #6b7280;
    --accent: #2a4c89;
    --underline: rgba(42, 76, 137, 0.3);
    --tag-bg: #eaeff7;
    --tag-fg: #223e6e;
    --hairline: #e3e8f0;
    --serif: Charter, "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Songti SC", "Noto Serif CJK SC", serif;
    --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #10141b;
      --text: #e4e7ec;
      --muted: #939eae;
      --accent: #9dbdf0;
      --underline: rgba(157, 189, 240, 0.35);
      --tag-bg: #1e2a3f;
      --tag-fg: #c3d4ee;
      --hairline: #252e3c;
    }
  }
  * { box-sizing: border-box; }
  html { background: var(--bg); }
  body {
    margin: 0 auto;
    padding: 3rem 1.5rem 2rem;
    max-width: 44rem;
    background: var(--bg);
    color: var(--text);
    font: 17px/1.7 var(--serif);
    -webkit-text-size-adjust: 100%;
  }
  ::selection { background: var(--tag-bg); color: var(--tag-fg); }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1.75rem;
    margin-bottom: 2.5rem;
  }
  h1 {
    margin: 0 0 0.65rem;
    font-size: 2.05rem;
    font-weight: 700;
    letter-spacing: -0.01em;
    line-height: 1.2;
    color: var(--accent);
  }
  .links {
    font-family: var(--sans);
    font-size: 0.88rem;
    letter-spacing: 0.01em;
    color: var(--muted);
  }
  .links a { text-decoration: none; white-space: nowrap; }
  .links a:hover { text-decoration: underline; text-underline-offset: 3px; }
  .links .sep { margin: 0 0.5rem; user-select: none; }
  header img {
    flex: none;
    width: 112px;
    height: 112px;
    border-radius: 50%;
    object-fit: cover;
    border: 1px solid var(--hairline);
    padding: 4px;
    background: var(--bg);
  }
  h2 {
    margin: 2.9rem 0 1rem;
    font-size: 1.4rem;
    font-weight: 700;
    color: var(--accent);
  }
  h3 { margin: 1.75rem 0 0.6rem; font-size: 1.1rem; font-weight: 700; color: var(--accent); }
  p { margin: 0 0 1rem; }
  a {
    color: var(--accent);
    text-decoration: underline;
    text-decoration-color: var(--underline);
    text-decoration-thickness: 1px;
    text-underline-offset: 3px;
  }
  a:hover { text-decoration-color: var(--accent); }
  a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 2px; }
  img { max-width: 100%; }
  ul { margin: 0 0 1rem; padding-left: 1.25rem; }
  li { margin-bottom: 0.55rem; }
  ul.pubs { list-style: none; padding-left: 0; }
  ul.pubs li { margin-bottom: 1.25rem; }
  ul.pubs em {
    font-style: normal;
    font-family: var(--sans);
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    padding: 0.2em 0.65em;
    border-radius: 999px;
    background: var(--tag-bg);
    color: var(--tag-fg);
    margin-right: 0.4rem;
  }
  footer {
    margin-top: 3.5rem;
    padding-top: 1.25rem;
    border-top: 1px solid var(--hairline);
    font-family: var(--sans);
    color: var(--muted);
    font-size: 0.8rem;
  }
  @media (max-width: 560px) {
    body { padding-top: 1.5rem; }
    header { flex-direction: column-reverse; align-items: flex-start; }
  }
  @media print {
    :root {
      --bg: #ffffff; --text: #000000; --muted: #444444; --accent: #000000;
      --underline: #999999;
      --tag-bg: #eeeeee; --tag-fg: #333333; --hairline: #cccccc;
    }
    body { padding: 0; max-width: none; }
    a { color: inherit; }
  }
</style>
</head>
<body>
<header>
  <div>
    <h1>$name</h1>
    <nav class="links">$links_html</nav>
  </div>
  $photo_html
</header>
<main>
$body_html
</main>
<footer>© $year $name · Last updated $updated</footer>
</body>
</html>
""")


def build_links_html(meta):
    entries = []
    if meta.get("email"):
        entries.append(("Email", "mailto:" + meta["email"]))
    entries.extend(meta["links"])
    anchors = [f'<a href="{html.escape(url, quote=True)}">{html.escape(label, quote=False)}</a>'
               for label, url in entries]
    return '<span class="sep" aria-hidden="true">·</span>'.join(anchors)


def build(source_text):
    meta, body_lines, first_lineno = parse(source_text)
    photo_html = ""
    if meta.get("photo"):
        alt = meta.get("photo_alt", meta["name"])
        photo_html = (f'<img src="{html.escape(meta["photo"], quote=True)}" '
                      f'alt="{html.escape(alt, quote=True)}" width="110" height="110">')
    today = datetime.date.today()
    page = PAGE.substitute(
        title=html.escape(meta.get("title", meta["name"]), quote=False),
        description=html.escape(meta["description"], quote=True),
        name=html.escape(meta["name"], quote=False),
        links_html=build_links_html(meta),
        photo_html=photo_html,
        body_html=render_body(body_lines, first_lineno),
        year=today.strftime("%Y"),
        updated=today.strftime("%B %Y"),
    )
    return meta, page


def check(meta, source_text, page):
    errors = []
    urls = [url for _, url in LINK_RE.findall(source_text)]
    urls += [url for _, url in meta["links"]]
    if meta.get("email"):
        urls.append("mailto:" + meta["email"])
    for url in urls:
        if f'href="{html.escape(url, quote=True)}"' not in page:
            errors.append(f"link missing from output: {url}")
    local = [url for url in urls if not re.match(r"[a-z][a-z0-9+.-]*:", url)]
    if meta.get("photo"):
        local.append(meta["photo"])
    for path in local:
        if not (ROOT / path.split("#")[0]).exists():
            errors.append(f"referenced local file does not exist: {path}")
    if "<script" in page.lower():
        errors.append("output unexpectedly contains a <script> tag")
    for marker in ("color-scheme: light dark", "prefers-color-scheme: dark"):
        if marker not in page:
            errors.append(f"output is missing {marker!r}")
    for err in errors:
        print(f"check failed: {err}", file=sys.stderr)
    print(f"checked: {len(urls)} links ({len(local)} local files), "
          f"{page.count('<h2 ')} sections, {len(page.encode('utf-8'))} bytes")
    return not errors


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="build in memory and verify links/files instead of writing")
    args = ap.parse_args()
    if not CONTENT.exists():
        sys.exit(f"error: {CONTENT} not found")
    source_text = CONTENT.read_text(encoding="utf-8")
    meta, page = build(source_text)
    if args.check:
        sys.exit(0 if check(meta, source_text, page) else 1)
    OUTPUT.write_text(page, encoding="utf-8")
    print(f"wrote index.html: {len(page.encode('utf-8'))} bytes, "
          f"{page.count('href=')} links, {page.count('<h2 ')} sections")


if __name__ == "__main__":
    main()
