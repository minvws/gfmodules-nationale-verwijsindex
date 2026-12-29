# Log events

<!-- markdownlint-disable MD013 -->

Generated from `nvi.logging.events:Log` by `gfmodules.logging.event_overview`.
Do not edit by hand.

Each stream lists the events that reach it and the fields they carry there besides the context fields.
*any* means the event has no allow-list, so every field it is logged with reaches the stream.
*none* means the event carries only the context fields there.

## Context fields

Every event carries these on every stream, whenever the request context holds a value for them.

- `request_id`
- `ip`
- `user_agent`
- `client_trace_id`
- `correlation_id`
- `endpoint`
- `method`
- `scope`

The request context also holds these, but an event carries them only on the streams whose fields name them.

- `represented_organization_name`
- `represented_organization_identifier`
- `acting_organization_identifier`
- `acting_organization_name`

## Stream `public_inspect`

| Event | Id | Level | Fields |
| --- | --- | --- | --- |
| `REGISTERED_REFERRAL` | 900400 | INFO | `represented_organization_name`, `represented_organization_identifier`, `pseudonym_hash` |
| `REFERRAL_SEARCHED_ON_ID` | 900402 | INFO | `represented_organization_name`, `represented_organization_identifier`, `pseudonym_hash` |
| `REFERRAL_DELETED` | 900500 | INFO | `represented_organization_name`, `represented_organization_identifier`, `pseudonym_hash` |
| `ALL_PATIENT_REFERRALS_DELETED` | 900501 | WARNING | `represented_organization_name`, `represented_organization_identifier`, `pseudonym_hash`, `deleted_count` |
| `ALL_ORGANIZATION_REFERRALS_DELETED` | 900503 | CRITICAL | `represented_organization_name`, `represented_organization_identifier`, `deleted_count` |
| `LOCALIZATION_SUCCESS` | 900600 | INFO | `represented_organization_name`, `represented_organization_identifier`, `pseudonym_hash` |

## Stream `app`

| Event | Id | Level | Fields |
| --- | --- | --- | --- |
| `SYS_APP_STARTED` | 100601 | INFO | `version`, `config_path`, `crypto_service_api_enabled` |
| `SYS_APP_STOPPED` | 100602 | INFO | `shutdown_reason`, `last_exception_type` |
| `SYS_APP_CRASHED` | 100602 | CRITICAL | `shutdown_reason`, `last_exception_type` |
| `SYS_UNHANDLED_EXCEPTION` | 100604 | ERROR | `exception_type`, `endpoint`, `method` |
| `SYS_MISSING_CORRELATION_ID` | 100628 | ERROR | `endpoint`, `method` |
| `HEALTH_UNHEALTHY` | 100600 | ERROR | `component`, `status`, `error_detail` |
| `SYS_DB_CONNECTION_FAILED` | 100603 | ERROR | `error_type`, `retry_attempt`, `backoff_seconds` |
| `SYS_DB_SCHEMA_ERROR` | 100605 | ERROR | `exception_type`, `table`, `column`, `value_length`, `column_limit` |
| `SYS_DB_OPERATION_FAILED` | 100626 | WARNING | `exception_type`, `table`, `constraint` |
| `INVALID_REQUEST` | 100607 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `REGISTERED_REFERRAL` | 900400 | INFO | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name` |
| `IDEMPOTENT_REGISTRATION` | 900401 | INFO | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name` |
| `REFERRAL_SEARCHED_ON_ID` | 900402 | INFO | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name` |
| `REFERRALS_QUERIED` | 900403 | INFO | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `result_count` |
| `REFERRAL_REGISTRATION_FAILED` | 900404 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `REFERRAL_REGISTRATION_ERROR` | 900404 | ERROR | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `REFERRAL_ACCESS_DENIED` | 900405 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `resource_organization_identifier` |
| `REFERRAL_QUERY_FAILED` | 900406 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `REFERRAL_QUERY_ERROR` | 900406 | ERROR | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `REFERRAL_DELETED` | 900500 | INFO | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name` |
| `ALL_PATIENT_REFERRALS_DELETED` | 900501 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `deleted_count` |
| `ALL_ORGANIZATION_REFERRALS_DELETED` | 900503 | CRITICAL | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `deleted_count` |
| `REFERRALS_DELETE_FAILED` | 900504 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `REFERRALS_DELETE_ERROR` | 900504 | ERROR | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `LOCALIZATION_SUCCESS` | 900600 | INFO | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `pseudonym_hash` |
| `LOCALIZATION_FAILED` | 900601 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `error_reason`, `http_status` |
| `LOCALIZATION_ERROR` | 900601 | ERROR | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `error_reason`, `http_status` |
| `LOCALIZATION_NO_MATCH` | 900602 | INFO | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `result_count` |
| `ACCESS_REQUEST` | 100 | INFO | `endpoint`, `method`, `status_code`, `status_code_missing`, `duration_ms`, `body`, `body_truncated` |

## Stream `siem`

| Event | Id | Level | Fields |
| --- | --- | --- | --- |
| `SYS_APP_STOPPED` | 100602 | INFO | `shutdown_reason` |
| `SYS_APP_CRASHED` | 100602 | CRITICAL | `shutdown_reason` |
| `SYS_UNHANDLED_EXCEPTION` | 100604 | ERROR | `exception_type`, `endpoint`, `method` |
| `HEALTH_UNHEALTHY` | 100600 | ERROR | `component`, `status` |
| `SYS_DB_CONNECTION_FAILED` | 100603 | ERROR | `error_type` |
| `INVALID_REQUEST` | 100607 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `REFERRAL_REGISTRATION_FAILED` | 900404 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `REFERRAL_REGISTRATION_ERROR` | 900404 | ERROR | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `REFERRAL_ACCESS_DENIED` | 900405 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `resource_organization_identifier` |
| `REFERRAL_QUERY_FAILED` | 900406 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `REFERRAL_QUERY_ERROR` | 900406 | ERROR | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `ALL_PATIENT_REFERRALS_DELETED` | 900501 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `deleted_count` |
| `ALL_ORGANIZATION_REFERRALS_DELETED` | 900503 | CRITICAL | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `deleted_count` |
| `REFERRALS_DELETE_FAILED` | 900504 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `REFERRALS_DELETE_ERROR` | 900504 | ERROR | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `http_status`, `error_reason` |
| `LOCALIZATION_SUCCESS` | 900600 | INFO | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `result_count` |
| `LOCALIZATION_FAILED` | 900601 | WARNING | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `error_reason`, `http_status` |
| `LOCALIZATION_ERROR` | 900601 | ERROR | `represented_organization_identifier`, `acting_organization_identifier`, `acting_organization_name`, `error_reason`, `http_status` |
