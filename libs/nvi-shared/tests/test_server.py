from nvi_shared.config import ConfigUvicorn
from nvi_shared.server import uvicorn_params


def test_uvicorn_params_include_certificates_only_with_ssl() -> None:
    config = ConfigUvicorn(use_ssl=True, ssl_base_dir="ssl", ssl_cert_file="server.cert", ssl_key_file="server.key")

    assert uvicorn_params(config)["ssl_certfile"] == "ssl/server.cert"
    assert "ssl_certfile" not in uvicorn_params(config.model_copy(update={"use_ssl": False}))
