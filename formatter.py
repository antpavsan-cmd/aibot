
from markdown_it import MarkdownIt
from bs4 import BeautifulSoup, NavigableString, Tag
from html import escape
from urllib.parse import urlparse

md = MarkdownIt("default")

def render_list(node, depth=0):
	result = []
	ordered = node.name == "ol"
	items = node.find_all("li", recursive=False)

	for index, item in enumerate(items, 1):
		parts = []

		for child in item.children:
			if isinstance(child, Tag) and child.name in ("ul", "ol"):
				parts.append(render_list(child, depth + 1))
			else:
				parts.append(render_node(child))

		content = "".join(parts).strip()
		prefix = f"{index}. " if ordered else "• "
		indent = "\t" * depth

		result.append(indent + prefix + content)

	return "\n".join(result) + "\n"


def render_node(node):
	if isinstance(node, NavigableString):
		return escape(str(node))

	if not isinstance(node, Tag):
		return ""

	name = node.name

	if name == "ul" or name == "ol":
		return "\n" + render_list(node) + "\n"

	if name == "pre":
		code = node.find("code")
		if code:
			classes = code.get("class", [])
			language = next(
				(c.replace("language-", "") for c in classes if c.startswith("language-")),
				None
			)
			class_attr = f' class="language-{escape(language)}"' if language else ""
			return f"<pre><code{class_attr}>{escape(code.get_text())}</code></pre>\n\n"
		return f"<pre>{escape(node.get_text())}</pre>\n\n"

	children = "".join(render_node(child) for child in node.children)

	if name in ("strong", "b"):
		return f"<b>{children}</b>"

	if name in ("em", "i"):
		return f"<i>{children}</i>"

	if name in ("s", "del", "strike"):
		return f"<s>{children}</s>"

	if name == "code":
		return f"<code>{escape(node.get_text())}</code>"

	if name in ("h1", "h2", "h3", "h4", "h5", "h6"):
		return f"<b>{children.strip()}</b>\n\n"

	if name == "p":
		return children + "\n\n"

	if name == "blockquote":
		return f"<blockquote>{children.strip()}</blockquote>\n\n"

	if name == "a":
		href = node.get("href", "")
		scheme = urlparse(href).scheme.lower()

		if scheme not in ("http", "https", "tg", "mailto"):
			return children

		return f'<a href="{escape(href, quote=True)}">{children}</a>'

	if name == "br":
		return "\n"

	if name == "hr":
		return "\n──────────\n\n"

	if name == "img":
		return escape(node.get("alt", ""))

	return children


def format_text(text):
	tokens = md.render(text)
	soup = BeautifulSoup(tokens, "html.parser")
	return "".join(render_node(child) for child in soup.contents).strip()
