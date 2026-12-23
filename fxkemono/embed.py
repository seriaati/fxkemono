"""Discord component embeds: https://docs.discord.com/developers/link-previews/component-embeds."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from .kemono import IMAGE_URL, SITE_URL
from .markdown import cut, escape, html_to_markdown, link, one_line

if TYPE_CHECKING:
    from .kemono import Creator, Post

type Component = dict[str, Any]

# Discord silently shows the Open Graph tags instead when the JSON is larger
MAX_BYTES = 3000
MAX_BODY = 600
# Below this, images and file names are crowding out the text
MIN_BODY = 200
ACCENT_COLOR = 0xFFBB99  # Kemono's link color

IMAGE_EXTENSIONS = {"jpg", "jpeg", "jpe", "png", "gif", "webp"}
VIDEO_EXTENSIONS = {"mp4", "webm", "mov", "m4v", "mkv"}
SERVICES = {
    "patreon": "Patreon",
    "fanbox": "Pixiv Fanbox",
    "gumroad": "Gumroad",
    "fantia": "Fantia",
    "boosty": "Boosty",
    "subscribestar": "SubscribeStar",
    "dlsite": "DLsite",
}


@dataclass(frozen=True)
class Level:
    images: int
    file_names: int
    text_divisor: int


# Tried in order until the post fits. 10 images is Discord's limit for a whole embed
LEVELS = (
    Level(images=10, file_names=5, text_divisor=1),
    Level(images=10, file_names=2, text_divisor=1),
    Level(images=6, file_names=2, text_divisor=1),
    Level(images=6, file_names=0, text_divisor=2),
    Level(images=4, file_names=0, text_divisor=3),
    Level(images=1, file_names=0, text_divisor=4),
)
# Fewer images than this are only worth it when nothing else fits
MIN_IMAGES = 6


def creator_url(service: str, user: str) -> str:
    return f"{SITE_URL}/{service}/user/{user}"


def post_url(post: Post) -> str:
    return f"{creator_url(post['service'], post['user'])}/post/{post['id']}"


def post_title(post: Post) -> str:
    title = (post["title"] or "").strip()
    if post["service"] == "subscribestar":
        # Its posts have no titles, Kemono fills in the first 60 characters of the text
        title = title.split("\n", maxsplit=1)[0]
    return one_line(title) or "Untitled"


def post_body(post: Post) -> str:
    body = html_to_markdown(post["content"])
    first_line, _, rest = body.partition("\n")
    # Gumroad and SubscribeStar posts start by repeating the title
    return rest if first_line.strip("*") == escape(post_title(post)) else body


def _post_files(post: Post) -> list[dict[str, str]]:
    # The main file is usually repeated in the attachments
    unique = {file["path"]: file for file in [post["file"], *post["attachments"]] if file}
    return list(unique.values())


def _images(files: list[dict[str, str]]) -> list[dict[str, str]]:
    return [file for file in files if _extension(file) in IMAGE_EXTENSIONS]


def post_thumbnails(post: Post) -> list[str]:
    return [_thumbnail_url(image) for image in _images(_post_files(post))]


def _timestamp(iso: str, style: str) -> str:
    seconds = datetime.fromisoformat(iso).replace(tzinfo=UTC).timestamp()
    return f"<t:{int(seconds)}:{style}>"


def _extension(file: dict[str, str]) -> str:
    return file["path"].rsplit(".", maxsplit=1)[-1].lower()


def _thumbnail_url(image: dict[str, str]) -> str:
    # The servers with the original files (and videos) time out, and Discord drops the whole embed
    # when its media takes longer than 10 seconds
    return f"{IMAGE_URL}/thumbnail/data{image['path']}"


def _text(content: str) -> Component:
    return {"type": 10, "content": content}


def _separator(*, divider: bool, spacing: int = 2) -> Component:
    return {"type": 14, "divider": divider, "spacing": spacing}


def _buttons(*buttons: tuple[str, str]) -> Component:
    return {
        "type": 1,
        "components": [
            {"type": 2, "style": 5, "label": label[:80], "url": url} for label, url in buttons
        ],
    }


def _header(texts: list[Component], service: str, user: str) -> list[Component]:
    # DLsite creators have no icon on Kemono, linking to one gives a 404
    if service == "dlsite":
        return texts
    icon = {"type": 11, "media": {"url": f"{IMAGE_URL}/icons/{service}/{user}"}}
    return [{"type": 9, "components": texts, "accessory": icon}]


def _container(components: list[Component]) -> Component:
    return {"type": 17, "accent_color": ACCENT_COLOR, "components": components}


def _serialize(container: Component) -> str:
    data = json.dumps({"component": container}, ensure_ascii=False, separators=(",", ":"))
    # Post text must not be able to close the surrounding <script> tag
    return data.replace("<", "\\u003c")


class _PostEmbed:
    def __init__(self, post: Post, creator: Creator) -> None:
        self.post = post
        self.creator_name = one_line(creator["name"]) or post["user"]
        self.body = post_body(post)

        files = _post_files(post)
        self.images = _images(files)
        self.videos = [f for f in files if _extension(f) in VIDEO_EXTENSIONS]
        self.others = [f for f in files if f not in self.images and f not in self.videos]

    def compose(self, level: Level, body_length: int) -> str:
        post = self.post
        profile = creator_url(post["service"], post["user"])
        components = [
            *self._head(level, body_length, profile),
            *self._gallery(level),
            *self._poll(level),
            *self._link(level),
            *self._file_names(level),
            _separator(divider=True),
        ]
        if footer := self._footer(level):
            components.extend([_text(footer), _separator(divider=False, spacing=1)])
        components.append(_buttons(("Open post", post_url(post)), (self.creator_name, profile)))
        return _serialize(_container(components))

    def _head(self, level: Level, body_length: int, profile: str) -> list[Component]:
        post = self.post
        title = cut(escape(post_title(post)), 150 // level.text_divisor)
        creator = link(escape(self.creator_name), profile)
        texts = [
            _text(f"### {link(title, post_url(post))}\n-# {creator} · {SERVICES[post['service']]}")
        ]
        if body := cut(self.body, body_length):
            texts.append(_text(body))
        return _header(texts, post["service"], post["user"])

    def _gallery(self, level: Level) -> list[Component]:
        if not self.images:
            return []
        items = [{"media": {"url": _thumbnail_url(image)}} for image in self.images[: level.images]]
        return [_separator(divider=False), {"type": 12, "items": items}]

    def _poll(self, level: Level) -> list[Component]:
        poll = self.post["poll"]
        if not poll:
            return []
        title = cut(escape(one_line(poll["title"]) or "Poll"), 100 // level.text_divisor)
        votes = sum(choice["votes"] for choice in poll["choices"])
        lines = [f"📊 **{title}** · {votes:,} votes"]
        for choice in poll["choices"][:8]:
            label = cut(escape(one_line(choice["text"])), 60 // level.text_divisor)
            lines.append(f"- {label} — **{choice['votes']:,}**")
        return [_separator(divider=False), _text("\n".join(lines))]

    def _link(self, level: Level) -> list[Component]:
        embed = self.post["embed"]
        if not embed or not embed.get("url"):
            return []
        subject = one_line(embed.get("subject"))
        label = cut(escape(subject), 100 // level.text_divisor)
        content = f"**{link(label, embed['url'])}**" if label else embed["url"]
        return [_separator(divider=False), _text(f"-# 🔗 Linked\n{content}")]

    def _file_names(self, level: Level) -> list[Component]:
        files = [("🎬", file) for file in self.videos] + [("📎", file) for file in self.others]
        if not files or not level.file_names:
            return []
        lines = [
            f"-# {icon} {cut(escape(one_line(file['name'])), 60)}"
            for icon, file in files[: level.file_names]
        ]
        if len(files) > level.file_names:
            lines.append(f"-# +{len(files) - level.file_names} more")
        return [_separator(divider=False), _text("\n".join(lines))]

    def _footer(self, level: Level) -> str:
        post = self.post
        parts = []
        if len(self.images) > level.images:
            parts.append(f"🖼️ **{level.images}** of **{len(self.images)}**")
        elif self.images:
            parts.append(f"🖼️ **{len(self.images)}**")
        if self.videos:
            parts.append(f"🎬 **{len(self.videos)}**")
        if self.others:
            parts.append(f"📎 **{len(self.others)}**")

        published, edited = post["published"], post["edited"]
        if published:
            parts.append(_timestamp(published, "f"))
            # Most services report the publish time as the edit time as well
            if edited and edited[:10] > published[:10]:
                parts.append(f"✏️ Edited {_timestamp(edited, 'd')}")
        elif post["added"]:
            parts.append(f"Archived {_timestamp(post['added'], 'f')}")

        if post["tags"]:
            parts.append(f"🏷️ {cut(escape(', '.join(post['tags'])), 100 // level.text_divisor)}")
        return " · ".join(parts)


def post_embed(post: Post, creator: Creator) -> str | None:
    """Build the serialized embed, or None if the post doesn't fit in Discord's size limit."""
    embed = _PostEmbed(post, creator)
    longest = min(len(embed.body), MAX_BODY)
    best = None

    for level in LEVELS:
        if best is not None and level.images < MIN_IMAGES:
            break

        def fits(length: int, level: Level = level) -> bool:
            return len(embed.compose(level, length).encode()) <= MAX_BYTES

        if not fits(0):
            continue

        # Binary search for the longest body that fits
        low, high = 0, longest
        while low < high:
            middle = math.ceil((low + high) / 2)
            if fits(middle):
                low = middle
            else:
                high = middle - 1

        best = embed.compose(level, low)
        if low >= min(longest, MIN_BODY):
            break

    return best


def creator_embed(creator: Creator) -> str:
    service, user = creator["service"], creator["id"]
    url = creator_url(service, user)
    details = SERVICES[service]
    if creator["public_id"] and creator["public_id"] != user:
        details += f" · @{escape(creator['public_id'])}"

    name = cut(escape(one_line(creator["name"]) or user), 150)
    stats = f"📝 **{creator['post_count']:,}** posts"
    if creator["updated"]:
        stats += f" · Updated {_timestamp(creator['updated'], 'R')}"

    return _serialize(
        _container(
            [
                *_header([_text(f"## {link(name, url)}\n-# {details}")], service, user),
                _separator(divider=True),
                _text(stats),
                _separator(divider=False, spacing=1),
                _buttons(("View profile", url)),
            ]
        )
    )
