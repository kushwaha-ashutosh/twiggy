"""Start Uvicorn with the event-loop policy required by psycopg on Windows."""

from __future__ import annotations

import asyncio
import os
import sys


def configure_event_loop() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def selector_loop_factory(use_subprocess: bool = False) -> asyncio.AbstractEventLoop:
    """Provide Uvicorn's supported loop-factory hook for Windows."""
    return asyncio.SelectorEventLoop()


if __name__ == "__main__":
    configure_event_loop()

    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        loop="run_server:selector_loop_factory",
    )
