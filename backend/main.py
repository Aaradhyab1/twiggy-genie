from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.routing import Route

from backend.api import router
from backend.errors import RequestError
from backend.mcp_server import mcp_app

WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # FastAPI doesn't start the MCP app's own lifespan.
    async with mcp_app.router.lifespan_context(mcp_app):
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(router)

# mount() would strip /mcp from the path.
app.router.routes.append(Route("/mcp", endpoint=mcp_app, include_in_schema=False))


@app.exception_handler(RequestError)
def show_request_error(_: Request, error: RequestError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=error.status)


# Missing until `npm run build` has run.
if (WEB_DIST / "index.html").is_file():
    app.frontend("/", directory=WEB_DIST, fallback="index.html")
