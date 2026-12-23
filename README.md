# FxKemono

Better Discord embeds for [Kemono](https://kemono.cr) links, made for [Embed Fixer](https://ef.seria.moe).

> [!WARNING]
> Kemono posts will likely contain NSFW material, and the embeds show their images without spoilers. Don't post these links in channels that aren't marked as NSFW.

## Usage

Replace `kemono.cr` with `fxkemono.seria.moe`:

| Page | Link |
|---|---|
| Post | `https://fxkemono.seria.moe/:service/user/:user/post/:post` |
| Creator | `https://fxkemono.seria.moe/:service/user/:user` |

Supports Patreon, Pixiv Fanbox, Gumroad, Fantia, Boosty, SubscribeStar and DLsite. Bots get the embed; browsers, and any page that can't be embedded, are redirected to Kemono.

## Limitations

- Images are 800px previews, and videos are only listed by name. Kemono's servers with the original files are too unreliable, and Discord drops an embed whose media takes over 10 seconds to load.
- Discord limits embeds to 3,000 bytes, so long posts are cut.

## Running

```bash
docker build -t fxkemono .
docker run -p 8000:8000 fxkemono
```

Or without Docker:

```bash
uv run python -m fxkemono
```

Both listen on port 8000 and need no configuration.

If you use Cloudflare, don't cache the pages: bots and browsers get different responses on the same URL.

To see an embed without posting it, use Discord's [Embed Debugger](https://discord.com/developers/embeds).
