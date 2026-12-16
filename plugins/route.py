
# (©) Shiva Tiwari | DARKFLIX
# Owner: @DarkVIPown
# Backup: @allhty4ku

from aiohttp import web

routes = web.RouteTableDef()


@routes.get("/", allow_head=True)
async def root_route_handler(request: web.Request):
    """DarkFlix web server health-check endpoint."""

    return web.json_response({
        "status": "online",
        "name": "DARKFLIX",
        "message": "DarkFlix File Sharing Bot is Running!",
        "owner": "@DarkVIPown",
        "support": "@Seeai_bbot",
    })
