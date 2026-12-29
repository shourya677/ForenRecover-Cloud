
from fastapi import FastAPI
from fastapi.responses import FileResponse
from starlette.staticfiles import StaticFiles

from backend.app.core.config import PROJECT_ROOT


def install_cloud_frontend(application: FastAPI):

    dist = PROJECT_ROOT / "frontend" / "dist"
    index = dist / "index.html"
    assets = dist / "assets"

    if not dist.is_dir():
        raise RuntimeError(
            "Cloud production frontend is missing."
        )

    if not index.is_file() or not assets.is_dir():
        raise RuntimeError(
            "Cloud production frontend is incomplete."
        )

    for name in ("favicon.svg", "icons.svg"):
        if not (dist / name).is_file():
            raise RuntimeError(
                "Required frontend asset is missing."
            )

    for path in [dist, *dist.rglob("*")]:

        if path.is_symlink() or path.is_junction():
            raise RuntimeError(
                "Linked production assets are prohibited."
            )

    @application.get(
        "/",
        include_in_schema=False,
    )
    def cloud_index():

        return FileResponse(
            index,
            media_type="text/html",
            headers={
                "Cache-Control": "no-store",
            },
        )

    application.mount(
        "/assets",
        StaticFiles(
            directory=str(assets),
            html=False,
            follow_symlink=False,
        ),
        name="cloud-assets",
    )

    @application.get(
        "/favicon.svg",
        include_in_schema=False,
    )
    def cloud_favicon():

        return FileResponse(
            dist / "favicon.svg",
            media_type="image/svg+xml",
        )

    @application.get(
        "/icons.svg",
        include_in_schema=False,
    )
    def cloud_icons():

        return FileResponse(
            dist / "icons.svg",
            media_type="image/svg+xml",
        )
