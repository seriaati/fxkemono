from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

import aiohttp
from aiohttp import web

from . import kemono
from .embed import (
    SERVICES,
    creator_embed,
    creator_url,
    post_body,
    post_embed,
    post_thumbnails,
    post_title,
    post_url,
)
from .markdown import cut
from .page import render

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

log = logging.getLogger("fxkemono")

GITHUB_URL = "https://github.com/seriaati/fxkemono"
SESSION = web.AppKey("session", aiohttp.ClientSession)
# Discord gives up on a page after 10 seconds, including the time it needs to load the images
TIMEOUT = aiohttp.ClientTimeout(total=6)
SERVICE = f"{{service:{'|'.join(SERVICES)}}}"
# Boosty usernames can contain dots
CREATOR_ROUTE = rf"/{SERVICE}/user/{{user:[\w-][\w.-]*}}"
POST_ROUTE = rf"{CREATOR_ROUTE}/post/{{post:[\w-]+}}"

routes = web.RouteTableDef()


@asynccontextmanager
async def http_session(app: web.Application) -> AsyncIterator[None]:
    async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
        app[SESSION] = session
        yield


@web.middleware
async def redirect_to_kemono(request: web.Request, handler: web.Handler) -> web.StreamResponse:
    """Send browsers, and bots whose embed can't be made, to the same page on Kemono."""
    original = web.HTTPFound(f"{kemono.SITE_URL}{request.rel_url.raw_path_qs}")
    if request.path in {"/", "/robots.txt"}:
        return await handler(request)
    if "bot" not in request.headers.get("User-Agent", "").lower():
        raise original

    try:
        return await handler(request)
    except web.HTTPException:
        raise original from None
    except aiohttp.ClientResponseError as e:
        log.warning("Kemono returned %s for %s", e.status, request.path)
    except TimeoutError, aiohttp.ClientError:
        log.warning("Could not reach Kemono for %s", request.path)
    except Exception:
        log.exception("Failed to embed %s", request.path)
    raise original


@routes.get("/")
async def root(_: web.Request) -> web.Response:  # ruff: ignore[unused-async] - required by aiohttp
    raise web.HTTPFound(GITHUB_URL)


@routes.get("/robots.txt")
async def robots(_: web.Request) -> web.Response:  # ruff: ignore[unused-async] - required by aiohttp
    return web.Response(text="User-agent: *\nDisallow: /")


@routes.get(POST_ROUTE)
@routes.get(f"{POST_ROUTE}/")
async def post_page(request: web.Request) -> web.Response:
    info = request.match_info
    post, creator = await kemono.get_post(
        request.app[SESSION], info["service"], info["user"], info["post"]
    )
    page = render(
        title=f"{post_title(post)} - {creator['name']}",
        description=cut(post_body(post), 300),
        url=post_url(post),
        embed=post_embed(post, creator),
        images=post_thumbnails(post),
    )
    return web.Response(text=page, content_type="text/html")


@routes.get(CREATOR_ROUTE)
@routes.get(f"{CREATOR_ROUTE}/")
async def creator_page(request: web.Request) -> web.Response:
    service, user = request.match_info["service"], request.match_info["user"]
    creator = await kemono.get_creator(request.app[SESSION], service, user)
    page = render(
        title=creator["name"],
        description=f"{creator['post_count']:,} posts from {SERVICES[service]}",
        url=creator_url(service, user),
        embed=creator_embed(creator),
    )
    return web.Response(text=page, content_type="text/html")


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    app = web.Application(middlewares=[redirect_to_kemono])
    app.cleanup_ctx.append(http_session)
    app.add_routes(routes)
    web.run_app(app, port=8000)


if __name__ == "__main__":
    main()
