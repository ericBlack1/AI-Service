"""Environment helpers."""


def is_production(app_env: str) -> bool:
    return app_env.lower() in {"production", "prod"}
