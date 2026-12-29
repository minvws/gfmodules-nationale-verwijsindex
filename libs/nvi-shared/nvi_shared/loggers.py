import logging

import gfmodules.logging as gflog


def service_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"{gflog.active_logger_root()}.{name}")
