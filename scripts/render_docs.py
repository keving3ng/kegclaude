#!/usr/bin/env python3
"""Render the standards/workflow markdown docs to a static HTML site.

Markdown stays the source of truth (agents load it). HTML is a generated view.
Stdlib only. Supports the markdown subset these docs use: headings, paragraphs,
lists, fenced code, tables, blockquotes, hr, and inline code/bold/italic/links.

Usage: python3 scripts/render_docs.py [output_dir]
"""
import html
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HOME_CLAUDE = Path.home() / ".claude"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "docs-site"

# (source path, output name, section)
SOURCES = [
    (HOME_CLAUDE / "tools.md", "tools", "Tooling standards"),
    (HOME_CLAUDE / "conventions.md", "conventions", "Standard of work"),
    (HOME_CLAUDE / "workbench.md", "workbench", "Workflow"),
    (REPO_ROOT / "workspace-router.md", "workspace-router", "Workflow"),
    (HOME_CLAUDE / "RTK.md", "rtk", "Tooling standards"),
    (REPO_ROOT / "README.md", "readme", "Environment reference"),
]

STYLE = """
:root{color-scheme:light dark;--bg:#fff;--fg:#1f2328;--muted:#656d76;--line:#d0d7de;--code:#f6f8fa;--accent:#0969da}
@media(prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--muted:#8b949e;--line:#30363d;--code:#161b22;--accent:#58a6ff}}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,system-ui,sans-serif}
.layout{display:flex;max-width:1100px;margin:0 auto}
nav{width:220px;padding:24px 16px;position:sticky;top:0;align-self:flex-start;font-size:14px}
nav h2{font-size:12px;text-transform:uppercase;color:var(--muted);margin:16px 0 4px}
nav a{display:block;padding:2px 0;color:var(--fg);text-decoration:none}
nav a.current{color:var(--accent);font-weight:600}
main{flex:1;padding:24px 32px;min-width:0}
a{color:var(--accent)}
code{background:var(--code);padding:.15em .35em;border-radius:4px;font-size:.9em}
pre{background:var(--code);padding:12px 16px;border-radius:6px;overflow-x:auto}
pre code{background:none;padding:0}
table{border-collapse:collapse;margin:12px 0}
th,td{border:1px solid var(--line);padding:6px 12px;text-align:left}
th{background:var(--code)}
blockquote{margin:0;padding:0 16px;color:var(--muted);border-left:4px solid var(--line)}
hr{border:0;border-top:1px solid var(--line)}
.src{color:var(--muted);font-size:13px}
"""


def render_inline(text: str) -> str:
    """Escape text, then apply inline markdown. Code spans are protected first."""
    code_spans: list[str] = []

    def stash_code(match: re.Match[str]) -> str:
        code_spans.append(f"<code>{html.escape(match.group(1))}</code>")
        return f"\x00{len(code_spans) - 1}\x00"

    text = re.sub(r"`([^`]+)`", stash_code, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"(?<![\w_])_([^_\s][^_]*)_(?![\w_])", r"<em>\1</em>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: code_spans[int(m.group(1))], text)


def split_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_table_separator(line: str) -> bool:
    return bool(re.match(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$", line))


def render_table(lines: list[str]) -> str:
    header = split_table_row(lines[0])
    rows = [split_table_row(line) for line in lines[2:]]
    head_html = "".join(f"<th>{render_inline(cell)}</th>" for cell in header)
    body_html = "".join(
        "<tr>" + "".join(f"<td>{render_inline(cell)}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{head_html}</tr></thead><tbody>{body_html}</tbody></table>"


def render_list(lines: list[str]) -> str:
    """Render a flat or two-level list. Indented items nest under the previous item."""
    ordered = bool(re.match(r"^\s*\d+\.\s", lines[0]))
    tag = "ol" if ordered else "ul"
    items: list[tuple[str, list[str]]] = []
    for line in lines:
        match = re.match(r"^(\s*)(?:[-*+]|\d+\.)\s+(.*)$", line)
        if match is None:
            continue
        indent, content = len(match.group(1)), match.group(2)
        if indent >= 2 and items:
            items[-1][1].append(content)
        else:
            items.append((content, []))
    out = [f"<{tag}>"]
    for content, children in items:
        child_html = ""
        if children:
            child_html = "<ul>" + "".join(f"<li>{render_inline(c)}</li>" for c in children) + "</ul>"
        out.append(f"<li>{render_inline(content)}{child_html}</li>")
    out.append(f"</{tag}>")
    return "".join(out)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def render_markdown(source: str) -> str:
    lines = source.splitlines()
    if lines and lines[0].strip() == "---":  # strip frontmatter
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end is not None:
            lines = lines[end + 1 :]
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        fence = re.match(r"^```(\w*)", line)
        if fence:
            i += 1
            block: list[str] = []
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i])
                i += 1
            i += 1
            lang = f' class="language-{fence.group(1)}"' if fence.group(1) else ""
            out.append(f"<pre><code{lang}>{html.escape(chr(10).join(block))}</code></pre>")
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2).strip()
            out.append(f'<h{level} id="{slugify(title)}">{render_inline(title)}</h{level}>')
            i += 1
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
            out.append("<hr>")
            i += 1
            continue
        if line.startswith("|") and i + 1 < len(lines) and is_table_separator(lines[i + 1]):
            table_lines = []
            while i < len(lines) and lines[i].startswith("|"):
                table_lines.append(lines[i])
                i += 1
            out.append(render_table(table_lines))
            continue
        if re.match(r"^\s*(?:[-*+]|\d+\.)\s+", line):
            list_lines = []
            while i < len(lines) and re.match(r"^\s*(?:[-*+]|\d+\.)\s+", lines[i]):
                list_lines.append(lines[i])
                i += 1
            out.append(render_list(list_lines))
            continue
        if line.startswith(">"):
            quote_lines = []
            while i < len(lines) and lines[i].startswith(">"):
                quote_lines.append(lines[i].lstrip("> ").rstrip())
                i += 1
            out.append(f"<blockquote><p>{render_inline(' '.join(quote_lines))}</p></blockquote>")
            continue
        if not line.strip():
            i += 1
            continue
        paragraph = []
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,6}\s|```|\||>|\s*(?:[-*+]|\d+\.)\s)", lines[i]):
            paragraph.append(lines[i].strip())
            i += 1
        if not paragraph:  # unmatched line shape; emit as-is to guarantee progress
            paragraph = [line.strip()]
            i += 1
        out.append(f"<p>{render_inline(' '.join(paragraph))}</p>")
    return "\n".join(out)


def render_nav(current_name: str) -> str:
    parts = ['<a href="index.html">Home</a>']
    sections: dict[str, list[tuple[str, str]]] = {}
    for _, name, section in SOURCES:
        sections.setdefault(section, []).append((name, name))
    for section, entries in sections.items():
        parts.append(f"<h2>{html.escape(section)}</h2>")
        for name, label in entries:
            css = ' class="current"' if name == current_name else ""
            parts.append(f'<a{css} href="{name}.html">{html.escape(label)}</a>')
    return "<nav>" + "".join(parts) + "</nav>"


def page(title: str, current_name: str, body: str, source_note: str) -> str:
    return (
        "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>{html.escape(title)}</title>"
        f"<style>{STYLE}</style></head><body><div class=\"layout\">{render_nav(current_name)}"
        f"<main>{body}<hr><p class=\"src\">{html.escape(source_note)}</p></main></div></body></html>"
    )


def main() -> int:
    output_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    index_items = []
    for source_path, name, section in SOURCES:
        if not source_path.exists():
            print(f"skip (missing): {source_path}", file=sys.stderr)
            continue
        body = render_markdown(source_path.read_text(encoding="utf-8"))
        note = f"Generated from {source_path}. Edit the markdown, not this file."
        (output_dir / f"{name}.html").write_text(page(name, name, body, note), encoding="utf-8")
        index_items.append(f'<li><a href="{name}.html">{html.escape(name)}</a> <span class="src">— {html.escape(section)}</span></li>')
        print(f"rendered {name}.html")
    index_body = "<h1>Standards &amp; workflow docs</h1><ul>" + "".join(index_items) + "</ul>"
    (output_dir / "index.html").write_text(
        page("Docs", "index", index_body, "Generated view. Source of truth: markdown."), encoding="utf-8"
    )
    print(f"output: {output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
