import html as html_module
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POSTS_DIR = ROOT / "posts"
OUTPUT_DIR = ROOT / "posts-output"
INDEX_FILE = ROOT / "index.html"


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
    return frontmatter, parts[1]

def add_date_if_missing(markdown: str, file_path: str):
    frontmatter, content = parse_frontmatter(markdown)
    if "date" not in frontmatter:
        # Add current date to frontmatter while preserving existing frontmatter
        from datetime import datetime
        current_date = datetime.now().strftime("%Y-%m-%d")
        
        # Reconstruct frontmatter with date added, preserving original format
        frontmatter_lines = []
        frontmatter_lines.append("---")
        
        # Add existing frontmatter fields first
        for key, value in frontmatter.items():
            frontmatter_lines.append(f"{key}: {value}")
        
        # Add date field
        frontmatter_lines.append(f"date: {current_date}")
        frontmatter_lines.append("---")
        
        new_frontmatter = "\n".join(frontmatter_lines) + "\n" + content
        return new_frontmatter
    return markdown

def should_add_date(file_path: str):
    # Check if this is the first time generating the file
    # For simplicity, we'll check if the file exists in posts-output
    output_slug = slugify(Path(file_path).stem)
    output_file = OUTPUT_DIR / f"{output_slug}.html"
    return not output_file.exists()


def slugify(text: str):
    # Remove file extension if present
    text = Path(text).stem
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    text = re.sub(r"[\s-]+", "-", text)
    return text.strip("-")


def render_inline(text: str):
    text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img src="\2" alt="\1" />', text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"(?<![\"'=])(https?://[^\s<>()]+)", r'<a href="\1">\1</a>', text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.*?)\*", r"<em>\1</em>", text)
    return text


def parse_table_row(line: str):
    row = line.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|"):
        row = row[:-1]
    return [cell.strip() for cell in row.split("|")]


def is_table_separator(line: str):
    cells = parse_table_row(line)
    return bool(cells) and all(re.match(r"^:?-{3,}:?$", cell) for cell in cells)


def markdown_to_html(markdown: str):
    normalized = markdown.replace("\r\n", "\n").strip()
    lines = normalized.split("\n")
    html_parts = []
    paragraph_lines = []
    list_stack = []
    in_code_block = False
    code_lang = ""
    code_block_content = []

    def flush_paragraph():
        if paragraph_lines:
            paragraph = " ".join(paragraph_lines).strip()
            if paragraph:
                html_parts.append(f"<p>{render_inline(paragraph)}</p>")
            paragraph_lines.clear()

    def close_current_item():
        if list_stack and list_stack[-1]["item_open"]:
            html_parts.append("</li>")
            list_stack[-1]["item_open"] = False

    def close_lists(level: int = 0):
        close_current_item()
        while len(list_stack) > level:
            html_parts.append("</ul>")
            list_stack.pop()

    def open_list(level: int):
        while len(list_stack) < level:
            html_parts.append("<ul>")
            list_stack.append({"item_open": False})

    def set_list_level(level: int):
        if len(list_stack) < level:
            open_list(level)
        elif len(list_stack) > level:
            close_lists(level)

    def heading_tag(level: int, text: str, indent: str = ""):
        return f'{indent}<h{level}>{render_inline(text)}</h{level}>'

    def next_non_empty(idx: int):
        j = idx + 1
        while j < len(lines):
            if lines[j].strip():
                return lines[j]
            j += 1
        return None

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            flush_paragraph()
            close_lists(0)
            if not in_code_block:
                in_code_block = True
                code_lang = stripped[3:].strip() if stripped[3:].strip() else "text"
                code_block_content = []
            else:
                in_code_block = False
                code = "\n".join(code_block_content)
                if code_lang:
                    html_parts.append(f"<pre data-lang=\"{code_lang}\"><code class=\"language-{code_lang}\">{html_module.escape(code, quote=False)}</code></pre>")
                else:
                    html_parts.append(f"<pre data-lang=\"text\"><code>{html_module.escape(code, quote=False)}</code></pre>")
                code_lang = ""
                code_block_content = []
            i += 1
            continue

        if in_code_block:
            code_block_content.append(line)
            i += 1
            continue

        if not stripped:
            flush_paragraph()
            next_line = next_non_empty(i)
            if not next_line or not re.match(r"^\s*-\s+", next_line):
                close_lists(0)
            i += 1
            continue

        if stripped.startswith(">"):
            flush_paragraph()
            close_lists(0)
            html_parts.append(f"<blockquote>{render_inline(stripped[1:].strip())}</blockquote>")
            i += 1
            continue

        if "|" in stripped and i + 1 < len(lines) and is_table_separator(lines[i + 1]):
            flush_paragraph()
            close_lists(0)
            headers = parse_table_row(line)
            alignments = parse_table_row(lines[i + 1])
            column_count = len(headers)
            table_parts = ["<div class='table-wrap'><table>", "<thead><tr>"]
            for index, header in enumerate(headers):
                alignment = alignments[index] if index < len(alignments) else ""
                align = "center" if alignment.startswith(":") and alignment.endswith(":") else "left" if alignment.startswith(":") or not alignment.endswith(":") else "right"
                table_parts.append(f"<th style='text-align: {align};'>{render_inline(header)}</th>")
            table_parts.append("</tr></thead><tbody>")
            i += 2
            while i < len(lines) and lines[i].strip() and "|" in lines[i]:
                cells = parse_table_row(lines[i])
                table_parts.append("<tr>")
                for index in range(column_count):
                    cell = cells[index] if index < len(cells) else ""
                    alignment = alignments[index] if index < len(alignments) else ""
                    align = "center" if alignment.startswith(":") and alignment.endswith(":") else "left" if alignment.startswith(":") or not alignment.endswith(":") else "right"
                    table_parts.append(f"<td style='text-align: {align};'>{render_inline(cell)}</td>")
                table_parts.append("</tr>")
                i += 1
            table_parts.extend(["</tbody></table></div>"])
            html_parts.append("".join(table_parts))
            continue

        if stripped.startswith("### "):
            flush_paragraph()
            close_lists(0)
            indent = "    " * 2  # 8 spaces for ### headings
            html_parts.append(heading_tag(3, stripped[4:].strip(), indent))
            i += 1
            continue

        if stripped.startswith("## "):
            flush_paragraph()
            close_lists(0)
            indent = "    "  # 4 spaces for ## headings
            html_parts.append(heading_tag(2, stripped[3:].strip(), indent))
            i += 1
            continue

        if stripped.startswith("# "):
            flush_paragraph()
            close_lists(0)
            html_parts.append(heading_tag(1, stripped[2:].strip()))
            i += 1
            continue

        list_match = re.match(r"^(\s*)-\s+(.*)$", line)
        if list_match:
            flush_paragraph()
            indent = list_match.group(1)
            level = indent.count("    ") + 1  # Each level is 4 spaces
            next_line = next_non_empty(i)
            has_child = False
            if next_line:
                next_match = re.match(r"^(\s*)-\s+", next_line)
                if next_match and len(next_match.group(1)) > len(indent):
                    has_child = True

            if len(list_stack) == level:
                close_current_item()
            set_list_level(level)

            if has_child:
                html_parts.append(f"{indent}<li>{render_inline(list_match.group(2).strip())}")
                list_stack[-1]["item_open"] = True
            else:
                html_parts.append(f"{indent}<li>{render_inline(list_match.group(2).strip())}</li>")
            i += 1
            continue

        paragraph_lines.append(stripped)
        i += 1

    flush_paragraph()
    close_lists(0)
    return "\n".join(html_parts)


def build_nav(current_page: str = "", base_path: str = "."):
    links = [
        ("Home", "index.html"),
        ("Posts", "posts.html"),
        ("Fun", "fun.html"),
        ("About Me", "about.html"),
    ]
    link_html = []
    for label, href in links:
        href_with_base = f"{base_path}/{href}" if base_path not in ("", ".") else href
        active = " class='active'" if current_page == href else ""
        link_html.append(f"<a href='{href_with_base}'{active}>{label}</a>")
    return f"<nav class='nav-links'>{''.join(link_html)}</nav>"


def build_page(title: str, current_page: str, content_html: str):
    return f"""<!DOCTYPE html>
<html lang='en'>
<head>
  <meta charset='UTF-8' />
  <meta name='viewport' content='width=device-width, initial-scale=1.0' />
  <title>{title}</title>
  <link rel='stylesheet' href='style.css' />
</head>
<body>
  <header class='site-header'>
    <div class='container nav-bar'>
      <a href='index.html' class='brand'>My Blog</a>
      {build_nav(current_page, '.')}
    </div>
  </header>
  {content_html}
</body>
</html>"""


def build_post_page(post, body_html):
    content_html = f"""<main class='container' style='padding: 2rem 0 4rem;'>
    <p class='eyebrow'>{post['date']}</p>
    <h1>{post['title']}</h1>
    <article class='post-content'>
      {body_html}
    </article>
  </main>"""
    return f"""<!DOCTYPE html>
<html lang='en'>
<head>
  <meta charset='UTF-8' />
  <meta name='viewport' content='width=device-width, initial-scale=1.0' />
  <title>{post['title']}</title>
  <link rel='stylesheet' href='../style.css' />
</head>
<body>
  <header class='site-header'>
    <div class='container nav-bar'>
      <a href='../index.html' class='brand'>My Blog</a>
      {build_nav('', '..')}
    </div>
  </header>
  {content_html}
</body>
</html>"""


def build_home_page(posts):
    cards = []
    for post in posts[:3]:
        cards.append(
            f"<article class='post-card'><h3>{post['title']}</h3><p>{post['date']}</p><a href='posts-output/{post['slug']}.html'>Read more →</a></article>"
        )
    card_html = "\n      ".join(cards) if cards else "<p class='hero-text'>No posts yet. Check back soon.</p>"
    content_html = f"""<main class='container' style='padding: 2rem 0 4rem;'>
    <section class='hero'>
      <div class='hero-content'>
        <p class='eyebrow'>Developer • Writer • Builder</p>
        <h1>Welcome to my corner of the web</h1>
        <p class='hero-text'>I write notes, share ideas, and I’m building a home for small experiments, thoughtful posts, and playful mini games.</p>
        <div class='hero-actions'>
          <a class='button' href='posts.html'>Browse posts</a>
          <a class='button secondary' href='fun.html'>See fun projects</a>
        </div>
      </div>
    </section>

    <section class='posts-section'>
      <div class='section-heading'>
        <h2>Latest posts</h2>
        <a class='text-link' href='posts.html'>View all →</a>
      </div>
      <div class='post-grid'>
        {card_html}
      </div>
    </section>

    <section class='about-section'>
      <div class='about-grid'>
        <div class='about-card'>
          <h2>What you can expect here</h2>
          <p>I like turning ideas into tiny projects, documenting what I learn, and making space for things that feel light, useful, or just fun.</p>
        </div>
        <div class='about-card'>
          <h3>Coming soon</h3>
          <ul>
            <li>More posts and notes</li>
            <li>A growing collection of mini games</li>
            <li>Small experiments and updates</li>
          </ul>
        </div>
      </div>
    </section>
  </main>"""
    return build_page("My Blog", "index.html", content_html)


def build_posts_page(posts):
    cards = []
    for post in posts:
        cards.append(
            f"<article class='post-card'><h3>{post['title']}</h3><p>{post['date']}</p><a href='posts-output/{post['slug']}.html'>Read more →</a></article>"
        )
    card_html = "\n      ".join(cards) if cards else "<p class='hero-text'>No posts yet.</p>"
    content_html = f"""<main class='container' style='padding: 2rem 0 4rem;'>
    <section class='posts-section'>
      <div class='section-heading'>
        <h2>All posts</h2>
        <a class='text-link' href='index.html'>Back home</a>
      </div>
      <div class='post-grid'>
        {card_html}
      </div>
    </section>
  </main>"""
    return build_page("Posts | My Blog", "posts.html", content_html)


def build_fun_page():
    content_html = """<main class='container' style='padding: 2rem 0 4rem;'>
    <section class='posts-section'>
      <div class='section-heading'>
        <h2>Fun & mini games</h2>
        <a class='text-link' href='index.html'>Back home</a>
      </div>
      <div class='post-grid'>
        <article class='post-card'>
          <h3>Mini games coming soon</h3>
          <p>I want to add small browser games here later, so this page is ready for them.</p>
        </article>
        <article class='post-card'>
          <h3>What I’m planning</h3>
          <p>Short interactive experiments, playful mechanics, and tiny challenges that are easy to try.</p>
        </article>
      </div>
    </section>
  </main>"""
    return build_page("Fun | My Blog", "fun.html", content_html)


def build_about_page():
    content_html = """<main class='container' style='padding: 2rem 0 4rem;'>
    <section class='about-section'>
      <div class='about-grid'>
        <div class='about-card'>
          <h2>About Me</h2>
          <p>I’m a curious builder who enjoys writing, tinkering, and making little tools that feel useful or delightful. This site is a place for notes, projects, and a growing collection of playful ideas.</p>
        </div>
        <div class='about-card'>
          <h3>Things I enjoy</h3>
          <ul>
            <li>Clear thinking and simple design</li>
            <li>Small side projects and prototypes</li>
            <li>Turning ideas into something people can try</li>
          </ul>
        </div>
      </div>
    </section>
  </main>"""
    return build_page("About Me | My Blog", "about.html", content_html)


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


def rewrite_assets(markdown: str, source_path: Path, output_slug: str):
    output_dir = OUTPUT_DIR / output_slug
    output_dir.mkdir(parents=True, exist_ok=True)
    source_dir = source_path.parent

    def replace_image(match):
        alt_text = match.group(1)
        raw_target = match.group(2).strip()

        if not raw_target or raw_target.startswith(("http://", "https://", "data:", "mailto:", "#")) or raw_target.startswith("/"):
            return match.group(0)

        target_path = raw_target.split("#", 1)[0].split("?", 1)[0]
        if not target_path:
            return match.group(0)

        candidate_paths = []
        normalized_target = Path(target_path)
        for base in [source_dir, source_dir.parent]:
            candidate_paths.append((base / normalized_target).resolve())

        if normalized_target.name:
            for match in source_dir.rglob(normalized_target.name):
                if match.is_file():
                    candidate_paths.append(match.resolve())

        seen = set()
        source_file = None
        for candidate in candidate_paths:
            if candidate in seen:
                continue
            seen.add(candidate)
            if candidate.exists() and candidate.is_file():
                source_file = candidate
                break

        if source_file is None:
            return match.group(0)

        try:
            relative_target = source_file.relative_to(source_dir)
        except ValueError:
            relative_target = Path(source_file.name)

        destination = output_dir / relative_target
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_file, destination)
        return f"![{alt_text}]({output_slug}/{relative_target.as_posix()})"

    return re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", replace_image, markdown)


def cleanup_orphaned_posts():
    """Delete posts in output directory that no longer exist in source posts directory"""
    if not OUTPUT_DIR.exists():
        return

    # Get all slugs from posts directory
    source_slugs = set()
    print("Source posts directory contents:")
    for entry in POSTS_DIR.iterdir():
        if entry.is_file() and entry.suffix.lower() == ".md":
            slug = slugify(entry.stem)
            source_slugs.add(slug)
            print(f"  - File: {entry.name} -> Slug: {slug}")
        elif entry.is_dir():
            markdown_files = list(entry.glob("*.md"))
            if markdown_files:
                slug = slugify(entry.name)
                source_slugs.add(slug)
                print(f"  - Directory: {entry.name} -> Slug: {slug}")

    # Get all slugs from output directory (both HTML files and directories)
    output_slugs = set()
    print("\nOutput directory contents:")
    for entry in OUTPUT_DIR.iterdir():
        if entry.is_file() and entry.suffix.lower() == ".html":
            slug = slugify(entry.stem)
            output_slugs.add(slug)
            print(f"  - File: {entry.name} -> Slug: {slug}")
        elif entry.is_dir():
            slug = slugify(entry.name)
            output_slugs.add(slug)
            print(f"  - Directory: {entry.name} -> Slug: {slug}")

    # Find orphaned slugs (in output but not in source)
    orphaned_slugs = output_slugs - source_slugs
    print(f"\nSource slugs: {sorted(source_slugs)}")
    print(f"Output slugs: {sorted(output_slugs)}")
    print(f"Orphaned slugs: {sorted(orphaned_slugs)}")

    if orphaned_slugs:
        print(f"\nCleaning up {len(orphaned_slugs)} orphaned posts...")
        for slug in orphaned_slugs:
            # Try both with and without .html extension
            orphaned_path = OUTPUT_DIR / slug
            orphaned_path_with_html = OUTPUT_DIR / f"{slug}.html"
            
            print(f"  - Checking: {orphaned_path} (exists: {orphaned_path.exists()}, is_file: {orphaned_path.is_file()}, is_dir: {orphaned_path.is_dir()})")
            print(f"  - Checking: {orphaned_path_with_html} (exists: {orphaned_path_with_html.exists()}, is_file: {orphaned_path_with_html.is_file()}, is_dir: {orphaned_path_with_html.is_dir()})")
            
            if orphaned_path_with_html.exists() and orphaned_path_with_html.is_file():
                try:
                    orphaned_path_with_html.unlink()
                    print(f"  - Deleted file: {orphaned_path_with_html.name}")
                except Exception as e:
                    print(f"  - ERROR deleting file {orphaned_path_with_html.name}: {e}")
            elif orphaned_path.exists() and orphaned_path.is_file():
                try:
                    orphaned_path.unlink()
                    print(f"  - Deleted file: {orphaned_path.name}")
                except Exception as e:
                    print(f"  - ERROR deleting file {orphaned_path.name}: {e}")
            elif orphaned_path_with_html.exists() and orphaned_path_with_html.is_dir():
                try:
                    shutil.rmtree(orphaned_path_with_html)
                    print(f"  - Deleted directory: {orphaned_path_with_html.name}")
                except Exception as e:
                    print(f"  - ERROR deleting directory {orphaned_path_with_html.name}: {e}")
            elif orphaned_path.exists() and orphaned_path.is_dir():
                try:
                    shutil.rmtree(orphaned_path)
                    print(f"  - Deleted directory: {orphaned_path.name}")
                except Exception as e:
                    print(f"  - ERROR deleting directory {orphaned_path.name}: {e}")
        print("Cleanup complete.")
    else:
        print("No orphaned posts to clean up.")
        
    return orphaned_slugs  # Return the orphaned slugs for potential debugging or logging

def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    
    # Clean up orphaned posts first
    cleanup_orphaned_posts()
    
    posts = []

    for source_path, source_name in discover_posts(POSTS_DIR):
        markdown_content = source_path.read_text(encoding="utf-8")
        frontmatter, body = parse_frontmatter(markdown_content)
        title = frontmatter.get("title", source_name.replace("-", " ").replace("_", " ").title())
        date = frontmatter.get("date", "")
        
        # Add date if missing (always add if missing, not just first time)
        if not date:
            markdown_content = add_date_if_missing(markdown_content, source_path)
            frontmatter, body = parse_frontmatter(markdown_content)
            date = frontmatter.get("date", "")
        
        slug = slugify(source_name)
        body_markdown = rewrite_assets(body.strip(), source_path, slug)
        body_html = markdown_to_html(body_markdown)
        (OUTPUT_DIR / f"{slug}.html").write_text(build_post_page({"title": title, "date": date, "slug": slug}, body_html), encoding="utf-8")
        posts.append({"title": title, "date": date, "slug": slug})

    site_root = INDEX_FILE.parent
    (site_root / "index.html").write_text(build_home_page(posts), encoding="utf-8")
    (site_root / "posts.html").write_text(build_posts_page(posts), encoding="utf-8")
    (site_root / "fun.html").write_text(build_fun_page(), encoding="utf-8")
    (site_root / "about.html").write_text(build_about_page(), encoding="utf-8")

    print(f"Generated {len(posts)} posts")


if __name__ == "__main__":
    main()
