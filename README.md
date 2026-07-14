# CriusT.github.io

Personal homepage of Boyu Tian, served by GitHub Pages as a plain static site.
No framework, no dependencies — one markdown file and one Python script.

## Editing content

Everything on the page lives in **`content/index.md`**. Edit it, rebuild, commit:

```sh
# 1. edit content/index.md
python3 build.py          # 2. regenerate index.html
git commit -am "update content" && git push   # 3. publish
```

Preview locally before pushing:

```sh
python3 -m http.server 8000   # then open http://localhost:8000
```

Sanity-check links and referenced files without writing anything:

```sh
python3 build.py --check
```

## Content format

`content/index.md` starts with a `---`-delimited header, followed by a
markdown body:

- **Header keys**: `name`, `description` (required); `title`, `photo`,
  `photo_alt`, `email` (optional); `link: Label | URL` (repeatable — these
  become the link row under the name, in order).
- **Body**: `##`/`###` headings, `- ` bullet lists, paragraphs,
  `[text](url)`, `**bold**`, `*italic*`. End a line with two spaces for a
  line break inside a paragraph or list item.
- The lists under `## Publications` and `## Open Source` are rendered
  without bullets. Publication entries: bold title line, author line, then
  `*VENUE YEAR*` rendered as a pill, each separated by two-space line breaks.
- Raw HTML is rejected — the build fails loudly with a line number rather
  than guessing.

## Repo layout

| Path | Role |
|---|---|
| `content/index.md` | the only file to edit day-to-day |
| `build.py` | generates `index.html` (Python 3 stdlib only) |
| `index.html` | generated output — don't edit by hand |
| `cv/` | CV sources (HTML + print CSS); `sh cv/build.sh [YYMM]` renders PDFs into `files/` via headless Chrome |
| `files/` | CV PDFs (old versions kept so shared links don't break) |
| `images/boyu.jpeg` | profile photo |
| `404.html` | static not-found page |
| `google5f7ac0db9efad753.html` | Google Search Console verification — keep |
| `.nojekyll` | **do not delete** — stops GitHub Pages from running Jekyll |
