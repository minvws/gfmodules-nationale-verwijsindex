import json
from pathlib import Path
from typing import Any

from nvi_shared.config import ConfigUvicorn


def read_version_file(path: Path) -> dict[str, Any] | None:
    try:
        content: dict[str, Any] = json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    return content


def read_version(path: Path) -> str:
    return str((read_version_file(path) or {}).get("version", "unknown"))


def uvicorn_params(config: ConfigUvicorn) -> dict[str, Any]:
    params: dict[str, Any] = {
        "host": config.host,
        "port": config.port,
        "reload": config.reload,
        "reload_delay": config.reload_delay,
        "reload_dirs": config.reload_dirs,
        "factory": True,
    }
    if config.use_ssl and config.ssl_base_dir and config.ssl_cert_file and config.ssl_key_file:
        params["ssl_keyfile"] = f"{config.ssl_base_dir}/{config.ssl_key_file}"
        params["ssl_certfile"] = f"{config.ssl_base_dir}/{config.ssl_cert_file}"
    return params
