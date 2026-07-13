"""ASGI entrypoint for uvicorn."""

import uvicorn

from stt.bootstrap.app_factory import create_app
from stt.core.config.settings import get_settings

app = create_app()


def run() -> None:
    """Run the service with uvicorn."""
    settings = get_settings()
    uvicorn.run(
        "stt.main:app",
        host="0.0.0.0",
        port=settings.api_port,
        reload=settings.app_env == "development",
    )


if __name__ == "__main__":
    run()
