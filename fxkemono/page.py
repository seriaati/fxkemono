from __future__ import annotations

from html import escape
from typing import TYPE_CHECKING

from .embed import ACCENT_COLOR

if TYPE_CHECKING:
    from collections.abc import Sequence

MAX_OG_IMAGES = 4  # Discord shows at most this many without a component embed


def render(
    *, title: str, description: str, url: str, embed: str | None, images: Sequence[str] = ()
) -> str:
    metas = [
        ("og:site_name", "Kemono"),
        ("og:title", title),
        ("og:description", description),
        ("og:url", url),
        ("theme-color", f"#{ACCENT_COLOR:06X}"),
        ("twitter:card", "summary_large_image"),
        *(("og:image", image) for image in images[:MAX_OG_IMAGES]),
    ]
    tags = "".join(
        f'<meta property="{name}" content="{escape(content)}">' for name, content in metas
    )
    script = (
        f'<script id="discord:component-embed" type="application/json">{embed}</script>'
        if embed
        else ""
    )
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        f"<title>{escape(title)}</title>{tags}{script}</head></html>"
    )
