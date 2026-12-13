import mimetypes
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from sqlmodel import SQLModel, create_engine

from app.routers import categories, dashboard, investments, statements, theme

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def create_app(data_dir: Path = DEFAULT_DATA_DIR, web_dir: Path | None = None) -> FastAPI:
    """Create the API, which also serves the built web app if web_dir is given."""
    uploads_dir = data_dir / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{data_dir / 'budget.sqlite3'}")
    SQLModel.metadata.create_all(engine)

    app = FastAPI(title="Budget API")
    app.state.engine = engine
    app.state.uploads_dir = uploads_dir
    # The API has no login, so only answer requests addressed to this computer.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.include_router(statements.router)
    app.include_router(dashboard.router)
    app.include_router(categories.router)
    app.include_router(investments.router)
    app.include_router(theme.router)
    if web_dir:
        # Windows looks file types up in its registry, where other programs can change them.
        # Browsers refuse to run scripts of the wrong type, which leaves an empty window.
        mimetypes.add_type("text/javascript", ".js")
        mimetypes.add_type("text/css", ".css")
        app.mount("/", StaticFiles(directory=web_dir, html=True))
    return app
