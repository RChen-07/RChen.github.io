"""Build the blog from Markdown with python generate.py."""

import math
import re
import shutil
from datetime import date
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import quote, unquote, urlsplit

from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML

ROOT = Path(__file__).resolve().parent
POSTS_DIR = ROOT / "posts"
OUTPUT_DIR = ROOT / "posts-output"
INDEX_FILE = ROOT / "index.html"
PAGE = Template((ROOT / "template.html").read_text(encoding="utf-8"))


def parse_frontmatter(text: str):
    if not text.startswith("---\n"):
        return {}, text
    parts = text.split("\n---\n", 1)
    if len(parts) != 2:
        return {}, text
    frontmatter = {}
    for line in parts[0].splitlines()[1:]:
        if ":" in line:
            key, value = line.split(":", 1)
            frontmatter[key.strip()] = value.strip()
    if not frontmatter:
        return {}, text
    return frontmatter, parts[1]


def slugify(text: str):
    text = re.sub(r"[^\w\s-]", "", text.lower())
    return re.sub(r"[\s-]+", "-", text.replace("_", "")).strip("-")


def copy_post_image(url: str, source_path: Path, slug: str):
    """Resolve local Markdown images, including exports with stale folder names."""
    target = urlsplit(url)
    if target.scheme or target.netloc or not target.path or target.path.startswith("/"):
        return url

    folder = source_path.parent
    relative = Path(unquote(target.path))
    if relative.is_absolute() or not relative.name:
        return url

    def candidates():
        yield folder / relative
        yield folder.parent / relative
        yield from folder.rglob(relative.name)

    for path in candidates():
        image = path.resolve()
        if image.is_relative_to(POSTS_DIR.resolve()) and image.is_file():
            break
    else:
        return url

    asset = image.relative_to(folder) if image.is_relative_to(folder) else Path(image.name)
    destination = OUTPUT_DIR / slug / asset
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(image, destination)
    return target._replace(path=quote(f"{slug}/{asset.as_posix()}")).geturl()


BARE_URL = re.compile(r"""(https?://[^\s<>()"‘’“”「」，。；！？]+(?<![.,!?:;']))""")


class BlogRenderer(RendererHTML):
    """Keep Markdown's block structure and customize the blog's presentation."""

    def text(self, tokens, idx, options, env):
        # Posts use <br> inside tables. Leave all other embedded HTML escaped.
        text = tokens[idx].content
        if "http" in text and not sum(t.nesting for t in tokens[:idx] if t.tag == "a"):
            parts = [escape(part) for part in BARE_URL.split(text)]
            for i in range(1, len(parts), 2):
                parts[i] = f'<a href="{parts[i]}">{parts[i]}</a>'
            rendered = "".join(parts)
        else:
            rendered = escape(text)
        return re.sub(r"&lt;br\s*/?&gt;", "<br>", rendered, flags=re.IGNORECASE)

    def image(self, tokens, idx, options, env):
        if env.get("source"):
            token = tokens[idx]
            token.attrSet("src", copy_post_image(token.attrGet("src"), env["source"], env["slug"]))
        return super().image(tokens, idx, options, env)

    def table_open(self, tokens, idx, options, env):
        return '<div class="table-wrap"><table>\n'

    def table_close(self, tokens, idx, options, env):
        return "</table></div>\n"

    def fence(self, tokens, idx, options, env):
        token = tokens[idx]
        label = token.info.strip() or "Text"
        language = escape(label.split()[0].lower())
        # Separate the gutter so copying code preserves indentation and empty lines.
        lines = token.content.removesuffix("\n").count("\n") + 1
        numbers = "&#10;".join(map(str, range(1, lines + 1)))
        # Keep meaningful trailing spaces even when editors trim generated files.
        code = escape(token.content, quote=False)
        code = re.sub(r"[ \t]$", lambda m: f"&#{ord(m[0])};", code, flags=re.MULTILINE)
        return (
            f'<div class="code-block"><div class="code-label">{escape(label)}</div>'
            '<div class="code-scroll" tabindex="0">'
            f'<span class="line-numbers" aria-hidden="true">{numbers}</span>'
            f'<pre><code class="language-{language}">{code}</code></pre>'
            '</div></div>\n'
        )

    code_block = fence


MARKDOWN = MarkdownIt("commonmark", {"html": False}, renderer_cls=BlogRenderer).enable("table")


def markdown_to_html(markdown: str, *, source=None, slug=None, title=None):
    # Leading spaces and trailing newlines are significant in Markdown.
    env = {"source": source, "slug": slug}
    tokens = MARKDOWN.parse(markdown, env)
    if title:
        # The page already supplies the article title. Keep other sections intact.
        if (
            len(tokens) >= 3 and tokens[0].type == "heading_open" and tokens[0].tag == "h1"
            and tokens[1].content.casefold() == title.casefold()
        ):
            tokens = tokens[3:]
        if any(t.type == "heading_open" and t.tag == "h1" for t in tokens):
            for token in tokens:
                if token.type in ("heading_open", "heading_close"):
                    token.tag = f"h{min(6, int(token.tag[1]) + 1)}"
    return MARKDOWN.renderer.render(tokens, MARKDOWN.options, env)


ARROW = """<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M4 12h16m-7-7 7 7-7 7"/></svg>"""

GAMEPAD = """<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M7.5 5.5h9c3 0 4.1 2.5 4.8 6.5l.7 4.4c.6 3.9-2.6 4.1-4.1 2.4L15.5 16h-7l-2.4 2.8C4.6 20.5 1.4 20.3 2 16.4l.7-4.4c.7-4 1.8-6.5 4.8-6.5Z"/>
    <path d="M6 11h4m-2-2v4m7-1h.1m2.4-2h.1"/></svg>"""


def build_page(title, current_page, content_html, base=""):
    links = []
    for label, href in [
        ("Home", "index.html"),
        ("Posts", "posts.html"),
        ("Fun", "fun.html"),
        ("About me", "about.html"),
    ]:
        active = ' aria-current="page"' if current_page == href else ""
        links.append(f'<a href="{base}{href}"{active}>{label}</a>')
    return PAGE.substitute(
        title=escape(title), base=base, nav="\n        ".join(links), content=content_html
    )


def post_meta(post):
    stamp = post["date"]
    try:
        day = date.fromisoformat(stamp)
        display = f"{day:%b} {day.day}, {day.year}"
    except ValueError:
        display = stamp
    return (
        f'<div class="post-meta"><time datetime="{escape(stamp)}">{escape(display)}</time>'
        f'<span>{post["minutes"]} min read</span></div>'
    )


def build_post_page(post, body_html):
    title = escape(post["title"])
    content = f"""<main class="container reader" id="main">
    <a href="../posts.html" class="text-link back">{ARROW} All posts</a>
    <article>
      <header class="article-heading">
        <h1>{title}</h1>
        {post_meta(post)}
      </header>
      <div class="post-content">
{body_html}
      </div>
    </article>
  </main>"""
    return build_page(f'{post["title"]} | RChen', "posts.html", content, "../")


def post_card(post):
    slug = post["slug"]
    if post["cover"]:
        cover = f'<img src="assets/{slug}.webp" width="880" height="440" alt="">'
    else:
        cover = '<img class="placeholder" src="assets/cat.svg" width="80" height="70" alt="">'
    return f"""<article class="post-card">
          <a href="posts-output/{slug}.html">
            <div class="cover">{cover}</div>
            {post_meta(post)}
            <h3>{escape(post['title'])}</h3>
          </a>
        </article>"""


def build_home_page(posts):
    cards = "\n        ".join(post_card(post) for post in posts[:3]) or "<p>No posts yet.</p>"
    content = f"""<main class="container" id="main">
    <section class="hero">
      <div class="intro">
        <h1>Hi, I’m <span>RChen<svg viewBox="0 0 220 16" preserveAspectRatio="none" aria-hidden="true">
          <path fill="currentColor" d="M1 12Q75 -5 204 4Q232 8 207 10Q110 7 14 16Q0 16 1 12"/></svg></span>.</h1>
        <p>I write about AI, language learning, and the little projects I build along the way.</p>
        <div class="hero-actions">
          <a class="button" href="posts.html">Browse posts {ARROW}</a>
          <a class="button secondary" href="fun.html">{GAMEPAD} Fun stuff</a>
        </div>
      </div>
      <img class="desk" src="assets/desk.webp" alt="An orange cat snoozes beside a vintage computer, books and a mug of coffee." width="1104" height="736" fetchpriority="high">
    </section>
    <section class="latest">
      <div class="section-heading">
        <h2>Latest posts</h2>
        <a class="text-link" href="posts.html">View all posts {ARROW}</a>
      </div>
      <div class="post-grid">
        {cards}
      </div>
    </section>
  </main>"""
    return build_page("RChen | Personal blog", "index.html", content)


def build_posts_page(posts):
    rows = "\n      ".join(
        f"""<li><a class="post-row" href="posts-output/{post['slug']}.html">
          <h2>{escape(post['title'])}</h2>{post_meta(post)}{ARROW}
        </a></li>""" for post in posts
    ) or "<li>No posts yet.</li>"
    content = f"""<main class="container archive" id="main">
    <h1>All posts</h1>
    <ul class="post-list">
      {rows}
    </ul>
  </main>"""
    return build_page("Posts | RChen", "posts.html", content)


def build_fun_page():
    content = f"""<main class="container feature" id="main">
    <div>
      <h1>Fun stuff</h1>
      <p>I’m planning a collection of short browser games and small experiments you can try here.</p>
      <a class="text-link" href="posts.html">Read the latest posts {ARROW}</a>
    </div>
    <img class="feature-art" src="assets/workflow-clarification-agent-prompts.webp" width="880" height="440" alt="An orange cat watches the sunset from a desk.">
  </main>"""
    return build_page("Fun | RChen", "fun.html", content)


def build_about_page():
    content = f"""<main class="container feature" id="main">
    <div>
      <h1>About me</h1>
      <p>I’m RChen. I like turning small ideas into tools people can try, then writing about what worked and what I’d change.</p>
      <p>Recently I’ve been exploring how AI can help people learn Cantonese and how to get a clearer answer from a workflow assistant.</p>
      <a class="text-link" href="posts.html">Browse posts {ARROW}</a>
    </div>
    <img class="desk" src="assets/desk.webp" width="1104" height="736" alt="A cat napping on a desk.">
  </main>"""
    return build_page("About me | RChen", "about.html", content)


def discover_posts(posts_dir: Path):
    discovered = []
    for entry in sorted(posts_dir.iterdir()):
        if entry.is_file() and entry.suffix.lower() == ".md":
            discovered.append((entry, entry.stem))
        elif entry.is_dir():
            markdown_files = sorted(entry.glob("*.md"))
            if markdown_files:
                discovered.append((markdown_files[0], entry.name))
    return discovered


def publication_date(metadata, output):
    if metadata.get("date"):
        return metadata["date"]
    # Keep the first published date across builds, including pre-redesign pages.
    if output.is_file():
        match = re.search(
            r"""(?:<time datetime="|<p class='eyebrow'>)(\d{4}-\d{2}-\d{2})""",
            output.read_text(encoding="utf-8"),
        )
        if match:
            return match[1]
    return date.today().isoformat()


def reading_minutes(body):
    # Count Chinese characters separately from space-delimited words.
    latin, characters = re.subn(r"[\u3400-\u9fff]", " ", body)
    return max(1, math.ceil(characters / 400 + len(latin.split()) / 225))


def cleanup_orphaned_posts(slugs):
    for output in OUTPUT_DIR.glob("*.html"):
        if output.is_file() and output.stem not in slugs and output.stem == slugify(output.stem):
            output.unlink()
            assets = OUTPUT_DIR / output.stem
            if assets.is_dir():
                shutil.rmtree(assets)


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    sources = {}
    for path, name in discover_posts(POSTS_DIR):
        slug = slugify(name)
        if not slug or slug in sources:
            raise ValueError(f"Empty or duplicate post slug for {path}")
        sources[slug] = (path, name)

    posts = []
    for slug, (path, name) in sources.items():
        metadata, body = parse_frontmatter(path.read_text(encoding="utf-8-sig"))
        output = OUTPUT_DIR / f"{slug}.html"
        title = metadata.get("title")
        if not title:
            heading = re.match(r"\n*#[ \t]+(.+)", body)
            fallback = name.replace("-", " ").replace("_", " ")
            title = heading[1].strip() if heading else (fallback.title() if fallback.islower() else fallback)
        post = {
            "title": title,
            "date": publication_date(metadata, output),
            "slug": slug,
            "minutes": reading_minutes(body),
            "cover": (ROOT / "assets" / f"{slug}.webp").is_file(),
        }
        body_html = markdown_to_html(body, source=path, slug=slug, title=title)
        output.write_text(build_post_page(post, body_html), encoding="utf-8")
        posts.append(post)

    # Prefer illustrated entries when several posts share a publication date.
    posts.sort(key=lambda post: (post["date"], post["cover"]), reverse=True)
    site_root = INDEX_FILE.parent
    INDEX_FILE.write_text(build_home_page(posts), encoding="utf-8")
    (site_root / "posts.html").write_text(build_posts_page(posts), encoding="utf-8")
    (site_root / "fun.html").write_text(build_fun_page(), encoding="utf-8")
    (site_root / "about.html").write_text(build_about_page(), encoding="utf-8")
    cleanup_orphaned_posts(sources)
    print(f"Generated {len(posts)} posts")


if __name__ == "__main__":
    main()
