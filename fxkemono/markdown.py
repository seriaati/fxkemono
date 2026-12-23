from __future__ import annotations

import re
from html.parser import HTMLParser

MARKS = {
    "strong": "**",
    "b": "**",
    "h1": "**",
    "h2": "**",
    "h3": "**",
    "h4": "**",
    "em": "*",
    "i": "*",
    "s": "~~",
}
BLOCKS = {"p", "div", "ul", "ol", "blockquote", "h1", "h2", "h3", "h4"}
URL = re.compile(r"(https?://[^\s<>()]+)")
UNFINISHED_LINK = re.compile(r"(?<!\\)\[(?:\\.|[^\]\\])*\\?(?:\](?:\([^)]*)?)?\Z")


def escape(text: str) -> str:
    """Escape Markdown outside of URLs, a backslash inside one would break the link."""
    parts = URL.split(text)
    for i in range(0, len(parts), 2):
        part = re.sub(r"([\\*_~`|\[\]])", r"\\\1", parts[i])
        parts[i] = re.sub(r"^([>#-])", r"\\\1", part, flags=re.MULTILINE)
    return "".join(parts)


def link(label: str, url: str) -> str:
    """Link an already escaped label."""
    url = url.replace(" ", "%20").replace("(", "%28").replace(")", "%29")
    return f"[{label}]({url})"


def one_line(text: str | None) -> str:
    return " ".join((text or "").split())


def cut(text: str, length: int) -> str:
    """Cut Markdown without leaving half a link, half an escape or open bold text behind."""
    if len(text) <= length:
        return text
    text = UNFINISHED_LINK.sub("", text[:length]).rstrip(" \n\\")
    return f"{text}{'**' if text.count('**') % 2 else ''}…"


class _Converter(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.out: list[str] = []
        self.open: list[tuple[str, str, int]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "br":
            self.out.append("\n")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag in BLOCKS:
            self.out.append("\n")

        if tag == "a" or tag in MARKS:
            self.open.append((tag, dict(attrs).get("href") or "", len(self.out)))

    def handle_endtag(self, tag: str) -> None:
        if self.open and self.open[-1][0] == tag:
            _, href, start = self.open.pop()
            inner = "".join(self.out[start:])
            del self.out[start:]
            self.out.append(self._wrap(tag, href, inner))
        if tag in BLOCKS:
            self.out.append("\n")

    def handle_data(self, data: str) -> None:
        self.out.append(escape(re.sub(r"\s+", " ", data)))

    @staticmethod
    def _wrap(tag: str, href: str, inner: str) -> str:
        label = inner.strip()
        if not label:
            return inner

        if tag == "a":
            if not href.startswith(("http://", "https://")):
                return inner
            # Discord doesn't link labels that look like URLs themselves
            wrapped = href if "://" in label else link(label, href)
        elif MARKS[tag] in label:
            return inner
        else:
            wrapped = f"{MARKS[tag]}{label}{MARKS[tag]}"

        # Discord ignores marks with spaces on the inside
        return inner.replace(label, wrapped, 1)


def html_to_markdown(html: str | None) -> str:
    converter = _Converter()
    converter.feed(html or "")
    converter.close()
    lines = (line.strip() for line in "".join(converter.out).split("\n"))
    return "\n".join(line for line in lines if line and line != "-")
