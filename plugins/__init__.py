
# (©) Codexbotz
# @iryme

from aiohttp import web
from .route import routes


async def web_server():
    try:
        web_app = web.Application(client_max_size=30_000_000)
        web_app.add_routes(routes)
        return web_app

    except Exception:
        raise
