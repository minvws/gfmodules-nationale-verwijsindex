from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from nvi_shared.features import Feature, FeatureInfo, select_enabled
from nvi_shared.info import create_info_router

FEATURES = [
    Feature[bool](FeatureInfo(id="always", title="Always", description="On"), enabled=lambda _: True),
    Feature[bool](FeatureInfo(id="optional", title="Optional", description="Off"), enabled=lambda config: config),
]


def client(version_path: Path) -> TestClient:
    app = FastAPI()
    app.include_router(create_info_router("Example", "LOGO", version_path, lambda: select_enabled(FEATURES, False)))
    return TestClient(app)


def test_version_lists_only_enabled_features(tmp_path: Path) -> None:
    path = tmp_path / "version.json"
    path.write_text('{"version": "v1.0.0", "git_ref": "abc"}')

    response = client(path).get("/version.json")

    assert response.json()["version"] == "v1.0.0"
    assert [feature["id"] for feature in response.json()["features"]] == ["always"]
    assert "Version: v1.0.0" in client(path).get("/").text


def test_missing_version_file_is_reported(tmp_path: Path) -> None:
    missing = client(tmp_path / "version.json")

    assert missing.get("/version.json").status_code == 404
    assert "No version information found" in missing.get("/").text
