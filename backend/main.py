import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from starlette.routing import Route

from backend import catalog
from backend.mcp_server import mcp_app

WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"

STREAM_TEST_REPLY = "This reply was sent one word at a time from Python, so streaming works."
STREAM_TEST_DELAY_SECONDS = 0.15


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # FastAPI doesn't start the MCP app's own lifespan.
    async with mcp_app.router.lifespan_context(mcp_app):
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)

# mount() would strip /mcp from the path.
app.router.routes.append(Route("/mcp", endpoint=mcp_app, include_in_schema=False))


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/restaurants")
def search_restaurants(
    filters: Annotated[catalog.SearchFilters, Query()],
) -> catalog.SearchResults:
    return catalog.search(filters)


@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str) -> catalog.Menu:
    try:
        return catalog.get_menu(restaurant_id)
    except catalog.NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.get("/api/stream-test")
async def stream_test() -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        for word in STREAM_TEST_REPLY.split():
            yield f"data: {json.dumps({'text': word + ' '})}\n\n"
            await asyncio.sleep(STREAM_TEST_DELAY_SECONDS)
        yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


# Missing until `npm run build` has run.
if (WEB_DIST / "index.html").is_file():
    app.frontend("/", directory=WEB_DIST, fallback="index.html")
