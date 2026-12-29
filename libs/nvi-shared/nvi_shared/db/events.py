import logging

from gfmodules.logging import LogEvent, LoggingStreams

_APP = LoggingStreams.APP
_SIEM = LoggingStreams.SIEM


class DatabaseEvents:
    SYS_DB_CONNECTION_FAILED = LogEvent(
        "100603",
        logging.ERROR,
        (_APP, _SIEM),
        {_APP: ("error_type", "retry_attempt", "backoff_seconds"), _SIEM: ("error_type",)},
    )
    SYS_DB_SCHEMA_ERROR = LogEvent(
        "100605",
        logging.ERROR,
        (_APP,),
        {_APP: ("exception_type", "table", "column", "value_length", "column_limit")},
    )
    SYS_DB_OPERATION_FAILED = LogEvent(
        "100626",
        logging.WARNING,
        (_APP,),
        {_APP: ("exception_type", "table", "constraint")},
    )
