# RChen.github.io

[Visit the blog](https://rchen-07.github.io/RChen.github.io/)

## Build the site

Run these commands from the repository root with Python 3.10 or newer. Install the dependency once per Python environment.

```sh
python -m pip install -r requirements.txt
python generate.py
```

Open `index.html` to preview the site. After writing or removing a post, run `python generate.py` again. The generator rebuilds the home page, archive, Fun, About, and individual articles. It removes old article pages and their matching image folders from `posts-output/` when their sources disappear.

## Write a post

Save a Markdown file in `posts/`. For a post with local images, put one Markdown file and its images in the same subfolder, for example `posts/My Project/My Project.md` and `posts/My Project/image/diagram.png`.

````markdown
---
title: My Project
date: 2026-08-07
---

## What I learned

1. Start with one task.
   - Split it into steps.
   - Check each result.
2. Review the output.

![Diagram](image/diagram.png)

```python
if ready:
    print("Done")
```
````

- The title and date fields are optional. The first H1 or the filename supplies a missing title. A missing date defaults to the build date on first publication. Subsequent builds reuse the date in the generated page. Set a date explicitly to keep it across renames or clean builds.
- The generator uses CommonMark with tables. Align a nested list marker under the first character of its parent’s text. Two spaces work after `- ` and three after `1. `. Indent every line of a fenced block within a list by the same amount.
- Four leading spaces outside a list create a code block. To show triple backticks inside a code example, use four backticks for the outer fence.
- Raw HTML appears as text except for `<br>` line breaks. Code blocks keep their spacing and have a separate line-number column.
- For a home page cover, add a wide WebP image named after the article URL, such as `assets/my-project.webp` for `posts-output/my-project.html`. A cat icon appears when no cover is available.

## Site files

- `generate.py` renders posts and builds the page contents.
- `template.html` contains the shared header, navigation, and footer.
- `style.css` controls typography, indentation, responsive layout, and colors.
- `theme.js` remembers the theme choice. Posts are readable with JavaScript disabled.
- `post.html` redirects old query-string links to the generated pages.

Run `python -B -m unittest discover -s tests` to check the generator.
