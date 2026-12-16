import json
import logging
from pathlib import Path
from typing import Any, NewType

logger = logging.getLogger(__name__)

CapabilityStatement = NewType("CapabilityStatement", dict[str, Any])

ROOT_DIR = Path(__file__).parent.parent.parent
VERSION_FILE = ROOT_DIR / "version.json"


def load_capability_statement(version_file: Path = VERSION_FILE) -> CapabilityStatement:
    """
    Loads the static capability statement and adds the version of this build. The urls are not known until a
    request comes in, see `with_urls`.
    """
    with open(ROOT_DIR / "static" / "capability_statement.json", "r", encoding="utf-8") as f:
        statement = json.load(f)

    version = _load_version(version_file)
    if version is not None:
        statement["version"] = version
        statement["software"]["version"] = version

    return CapabilityStatement(statement)


def with_urls(statement: dict[str, Any], metadata_url: str) -> dict[str, Any]:
    """
    Returns a copy of the statement with the urls this server is reached at, taken from the url of the metadata
    request.
    """
    metadata_url = metadata_url.split("?", 1)[0]
    return {
        **statement,
        "url": metadata_url,
        "implementation": {**statement["implementation"], "url": metadata_url.removesuffix("/metadata")},
    }


def _load_version(version_file: Path) -> str | None:
    try:
        with open(version_file, "r", encoding="utf-8") as f:
            version = json.load(f).get("version")
    except (OSError, json.JSONDecodeError, AttributeError) as e:
        logger.info(f"Version info could not be loaded: {e}")
        return None
    return version if isinstance(version, str) and version else None
