"""Single-origin production entry point for the UI and existing API."""

from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .main import app

FRONTEND_DIST = Path(__file__).resolve().parents[3] / "frontend" / "build"
INDEX = FRONTEND_DIST / "index.html"
if not INDEX.is_file():
    raise RuntimeError("Run the frontend build before starting WikiRepère.")


async def site_index():
    return FileResponse(INDEX, headers={"Cache-Control": "no-cache"})


# The development API responds at '/'. In production that URL serves the UI.
app.router.routes[:] = [route for route in app.router.routes if route.path != "/"]
app.add_api_route("/", site_index, include_in_schema=False)
app.add_api_route("/analyser", site_index, include_in_schema=False)
app.add_api_route("/liens", site_index, include_in_schema=False)
app.add_api_route("/methode", site_index, include_in_schema=False)
app.add_api_route("/decouvrir", site_index, include_in_schema=False)
app.add_api_route("/direct", site_index, include_in_schema=False)
app.add_api_route("/direct/methode", site_index, include_in_schema=False)
app.mount("/", StaticFiles(directory=FRONTEND_DIST), name="frontend")
