from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request
from sqlmodel import Session


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as session:
        yield session


def get_uploads_dir(request: Request) -> Path:
    return request.app.state.uploads_dir


SessionDep = Annotated[Session, Depends(get_session)]
UploadsDirDep = Annotated[Path, Depends(get_uploads_dir)]
