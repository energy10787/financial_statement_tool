"""Remembers the theme here, because the desktop app's window forgets what pages store."""

from enum import StrEnum

from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.deps import SessionDep
from app.models import Setting

router = APIRouter(prefix="/api", tags=["theme"])


class Theme(StrEnum):
    LIGHT = "light"
    DARK = "dark"
    AUTO = "auto"  # the same as the computer


class ThemeChoice(BaseModel):
    theme: Theme


@router.get("/theme.js")
def theme_script(session: SessionDep) -> Response:
    """A script that the page runs before it is drawn, which data from the API would be too
    late for."""
    setting = session.get(Setting, "theme")
    theme = Theme(setting.value) if setting else Theme.AUTO
    return Response(
        f'document.documentElement.dataset.theme = "{theme}"\n',
        media_type="text/javascript",
        headers={"Cache-Control": "no-store"},
    )


@router.put("/theme", status_code=204)
def set_theme(choice: ThemeChoice, session: SessionDep) -> None:
    session.merge(Setting(name="theme", value=choice.theme))
    session.commit()
