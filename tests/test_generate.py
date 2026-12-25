import re
import sys
import tempfile
import unittest
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import generate


class GenerateTests(unittest.TestCase):
    def assert_block_order(self, html, expected):
        # Ignore formatting, attributes, and paragraph wrappers in loose lists.
        tags = re.findall(r"<(/?(?:ul|ol|li|h[1-6]|pre))\b", html)
        self.assertEqual(tags, expected.split())

    def test_list_indentation_and_dedent_before_heading(self):
        for indent in ("  ", "    ", "\t"):
            with self.subTest(indent=indent):
                markdown = f"# Title\n\n- first\n{indent}- nested\n- second\n\n## Section"
                html = generate.markdown_to_html(markdown)
                self.assert_block_order(html, "h1 /h1 ul li ul li /li /ul /li li /li /ul h2 /h2")
                self.assertIn("<li>nested</li>", html)
                self.assertIn("<li>second</li>", html)

    def test_numbered_list_with_multiple_levels_and_blank_lines(self):
        markdown = "1. First\n\n   - inner\n     - deeper\n\n   - next\n\n2. Second"
        html = generate.markdown_to_html(markdown)
        self.assert_block_order(html, "ol li ul li ul li /li /ul /li li /li /ul /li li /li /ol")

    def test_indented_code_preserves_first_indent_and_final_spaces(self):
        html = generate.markdown_to_html("    if ready:\n        run()  ")
        self.assertRegex(unescape(html), r"<code\b[^>]*>if ready:\n    run\(\)  \n?</code>")

    def test_fenced_code_stays_in_its_list_item(self):
        markdown = "- first\n\n  ```python\n  if a < b:\n\n      run()\n  ```\n\n- second"
        html = generate.markdown_to_html(markdown)
        self.assert_block_order(html, "ul li pre /pre /li li /li /ul")
        self.assertIn("language-python", html)
        self.assertRegex(html, r"<code\b[^>]*>if a &lt; b:\n\n    run\(\)\n?</code>")
        self.assertIn('aria-hidden="true">1\n2\n3</span>', unescape(html))

    def test_longer_fence_preserves_embedded_markdown(self):
        markdown = "````markdown\n```python\nprint('hello')\n```\n````"
        html = generate.markdown_to_html(markdown)
        self.assert_block_order(html, "pre /pre")
        self.assertIn("```python\nprint('hello')\n```", unescape(html))

    def test_links_are_not_nested_or_inserted_into_code(self):
        markdown = "Visit https://example.com or [https://test.com](https://test.com) and `https://code.com`."
        html = generate.markdown_to_html(markdown)
        self.assertEqual(html.count("<a "), 2)
        self.assertIn('<a href="https://example.com">https://example.com</a>', html)
        self.assertIn("<code>https://code.com</code>", html)

    def test_raw_html_is_escaped(self):
        html = generate.markdown_to_html("Example <script>alert(1)</script>")
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)

    def test_bare_url_excludes_quotes_and_punctuation(self):
        html = generate.markdown_to_html('Read "https://example.com/?x=1&y=2" or https://example.org。')
        self.assertIn('href="https://example.com/?x=1&amp;y=2"', html)
        self.assertIn('href="https://example.org"', html)

    def test_initial_horizontal_rule_is_not_frontmatter(self):
        markdown = "---\n\n- item\n  - child\n\n---\n"
        self.assertEqual(generate.parse_frontmatter(markdown), ({}, markdown))

    def test_duplicate_post_title_and_following_sections(self):
        markdown = "# Project\n\n# Part one\n\n## Detail\n\n# Part two"
        html = generate.markdown_to_html(markdown, title="Project")
        self.assertNotIn("Project", html)
        self.assert_block_order(html, "h2 /h2 h3 /h3 h2 /h2")

    def test_undated_posts_keep_publication_date(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "old.html"
            path.write_text("<p class='eyebrow'>2025-01-02</p>", encoding="utf-8")
            self.assertEqual(generate.publication_date({}, path), "2025-01-02")
            path.write_text(generate.post_meta({"date": "2025-01-02", "minutes": 1}), encoding="utf-8")
            self.assertEqual(generate.publication_date({}, path), "2025-01-02")
            self.assertEqual(generate.publication_date({"date": "2024-01-02"}, path), "2024-01-02")

    def test_markdown_to_html_renders_tables(self):
        markdown = "| Metric | Before | After |\n|:---|---:|:---:|\n| Tasks<br>done | 0/3 | 3/3 |\n"

        html = generate.markdown_to_html(markdown)

        self.assertRegex(html, r"""class=["']table-wrap["'][^>]*>\s*<table>""")
        self.assertRegex(html, r"Tasks<br\s*/?>done")
        for tag, align, value in (
            ("th", "left", "Metric"),
            ("th", "right", "Before"),
            ("th", "center", "After"),
            ("td", "right", "0/3"),
        ):
            self.assertRegex(html, rf"<{tag}\b[^>]*text-align:\s*{align}[^>]*>{value}</{tag}>")

    def test_folder_post_images_are_copied_only_outside_code(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            posts_dir = tmp_path / "posts"
            output_dir = tmp_path / "posts-output"
            post_dir = posts_dir / "Example Post"
            post_dir.mkdir(parents=True)
            image_dir = post_dir / "image"
            image_dir.mkdir(parents=True)
            image_path = image_dir / "demo.png"
            image_path.write_bytes(b"fake-image")
            markdown_path = post_dir / "Example Post.md"
            markdown = "![demo](../image/demo.png)\n\n`![literal](../image/demo.png)`"

            original_posts_dir = generate.POSTS_DIR
            original_output_dir = generate.OUTPUT_DIR
            generate.POSTS_DIR = posts_dir
            generate.OUTPUT_DIR = output_dir
            try:
                body = generate.markdown_to_html(markdown, source=markdown_path, slug="example-post")
            finally:
                generate.POSTS_DIR = original_posts_dir
                generate.OUTPUT_DIR = original_output_dir

            self.assertIn("example-post/image/demo.png", body)
            self.assertIn("<code>![literal](../image/demo.png)</code>", body)
            self.assertTrue((output_dir / "example-post" / "image" / "demo.png").exists())

    def test_fun_page_includes_project_covers_and_downloads(self):
        html = generate.build_fun_page()
        self.assertNotIn("planning a collection of short browser games", html)
        links = re.findall(r"""<a\b[^>]*\bhref=["']([^"']+)["']""", html)
        game = "https://raw.githubusercontent.com/RChen-07/The_Lost_Vault-Crownbearer/main"
        tool = "https://github.com/RChen-07/Auto_Clicker_and_Typer"
        for url in (
            "https://github.com/RChen-07/The_Lost_Vault-Crownbearer",
            f"{game}/Crownbearer.exe",
            f"{game}/Crownbearer-macOS.zip",
            tool,
            f"{tool}/releases/latest/download/AutoClicker-Windows-x64.exe",
            f"{tool}/releases/latest/download/AutoClicker-macOS-arm64.zip",
            f"{tool}/releases/latest/download/AutoClicker-macOS-x64.zip",
        ):
            self.assertIn(url, links)
        images = re.findall(r"""<img\b[^>]*\bsrc=["']([^"']+)["']""", html)
        for cover in ("assets/crownbearer.svg", "assets/auto-clicker.svg"):
            self.assertIn(cover, images)
            self.assertTrue((ROOT / cover).is_file(), cover)

    def test_main_writes_home_posts_fun_and_about_pages(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            posts_dir = tmp_path / "posts"
            output_dir = tmp_path / "posts-output"
            posts_dir.mkdir(parents=True)
            output_dir.mkdir(parents=True)
            index_file = tmp_path / "index.html"
            post_path = posts_dir / "Hello World.md"
            post_path.write_text("    if ready:\n        run()\n\nHello there.\n", encoding="utf-8")

            original_posts_dir = generate.POSTS_DIR
            original_output_dir = generate.OUTPUT_DIR
            original_index_file = generate.INDEX_FILE
            generate.POSTS_DIR = posts_dir
            generate.OUTPUT_DIR = output_dir
            generate.INDEX_FILE = index_file
            try:
                generate.main()
            finally:
                generate.POSTS_DIR = original_posts_dir
                generate.OUTPUT_DIR = original_output_dir
                generate.INDEX_FILE = original_index_file

            self.assertTrue(index_file.exists())
            self.assertTrue((tmp_path / "posts.html").exists())
            self.assertTrue((tmp_path / "fun.html").exists())
            self.assertTrue((tmp_path / "about.html").exists())
            article = (output_dir / "hello-world.html").read_text(encoding="utf-8")
            self.assertIn("if ready:\n    run()", article)
            self.assertIn("posts.html", index_file.read_text(encoding="utf-8"))
            self.assertIn("fun.html", index_file.read_text(encoding="utf-8"))
            self.assertIn("about.html", index_file.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
