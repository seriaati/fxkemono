from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import aiohttp

SITE_URL = "https://kemono.cr"
IMAGE_URL = "https://img.kemono.cr"

# Kemono answers 403 to scrapers that ask for JSON and tells them to send this instead
HEADERS = {"Accept": "text/css"}

type Post = dict[str, Any]
type Creator = dict[str, Any]


async def _get(session: aiohttp.ClientSession, path: str) -> dict[str, Any]:
    async with session.get(f"{SITE_URL}/api/v1{path}", headers=HEADERS) as response:
        response.raise_for_status()
        # The JSON is labelled text/css as well, which aiohttp would reject
        return await response.json(content_type=None)


async def get_creator(session: aiohttp.ClientSession, service: str, user: str) -> Creator:
    return await _get(session, f"/{service}/user/{user}/profile")


async def get_post(
    session: aiohttp.ClientSession, service: str, user: str, post_id: str
) -> tuple[Post, Creator]:
    data, creator = await asyncio.gather(
        _get(session, f"/{service}/user/{user}/post/{post_id}"), get_creator(session, service, user)
    )
    return data["post"], creator
