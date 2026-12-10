from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session


def get_db(request: Request) -> Generator[Session, None, None]:
    """HTTP 요청별 DB Session을 제공"""

    session_factory = (request.app.state.session_factory)

    with session_factory() as session:
        yield session

DBSession = Annotated[Session, Depends(get_db)]
