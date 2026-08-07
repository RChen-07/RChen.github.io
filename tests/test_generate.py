import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import generate


class GenerateTests(unittest.TestCase):
    def test_markdown_to_html_renders_nested_lists_and_code_blocks(self):
        markdown = "# Title\n\n## Section\n\n- first\n- second\n    - nested\n\n```python\nprint('hello')\n```\n"

        html = generate.markdown_to_html(markdown)

        self.assertIn("<h1>Title</h1>", html)
        self.assertIn("<h2>Section</h2>", html)
        self.assertIn("<ul", html)
        self.assertIn("<li>nested</li>", html)
        self.assertIn("<pre><code", html)
        self.assertIn("print('hello')", html)

    def test_markdown_to_html_turns_bare_urls_into_links(self):
        html = generate.markdown_to_html("Visit https://example.com for details.")

        self.assertIn('<a href="https://example.com">https://example.com</a>', html)

    def test_rewrite_assets_handles_folder_posts_with_images(self):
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
            markdown_path.write_text("![demo](../image/demo.png)", encoding="utf-8")

            original_posts_dir = generate.POSTS_DIR
            original_output_dir = generate.OUTPUT_DIR
            generate.POSTS_DIR = posts_dir
            generate.OUTPUT_DIR = output_dir
            try:
                body = generate.rewrite_assets(markdown_path.read_text(encoding="utf-8"), markdown_path, "example-post")
            finally:
                generate.POSTS_DIR = original_posts_dir
                generate.OUTPUT_DIR = original_output_dir

            self.assertIn("example-post/image/demo.png", body)
            self.assertTrue((output_dir / "example-post" / "image" / "demo.png").exists())


if __name__ == "__main__":
    unittest.main()
