"""Single-worker local server compatible with async psycopg on Windows."""

import asyncio
import sys

import uvicorn


def serve(port: int = 8000) -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    server = uvicorn.Server(
        uvicorn.Config("app.main:app", host="127.0.0.1", port=port, access_log=False)
    )
    asyncio.run(server.serve())


if __name__ == "__main__":
    serve()
