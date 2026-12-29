# GFmodules Nationale Verwijsindex Crypto Service API

This app is a crypto service for the Nationale Verwijs Index (NVI) and is part of
the 'Generieke Functies, lokalisatie en addressering' project of the Ministry of Health,
Welfare and Sport of the Dutch government. This application is responsible for handling the cryptographic
operations on the pseudonym from the NVI. It delegates those operations to an HSM API for secure key storage and
cryptographic operations.

## NVI usage flow

The steps below describe the flow of how the NVI uses the crypto service to go from a JWE to a hashed pseudonym.:

Initially, this APP will generate in the HSM a key pair for the NVI. The private key will be used to decrypt the
JWE and the public key will be registered with the PRS. This allows the PRS to encrypt the pseudonym using the
NVI's public key, which can then be decrypted by the NVI using its private key.

1. NVI receives an `JWE` and `blind_factor` from a registration
2. NVI sends the `JWE` and `blind_factor` to the crypto service
3. Crypto service decrypts the `JWE` using the HSM resulting in the `blinded_pseudonym`
4. Crypto service unblinds the `blinded_pseudonym` using the `blind_factor` to obtain the final `pseudonym`
5. Crypto service hashes the `pseudonym` using the HSM
6. Crypto service returns the hashed `pseudonym` to the NVI

## Usage

The application is a FastAPI application, so you can use the FastAPI documentation to see how to use the application.

## Getting started

See the [root README](../../README.md). This service runs on `http://localhost:8577`.

## Pseudonym configuration

The crypto service expects a signed pseudonym inside the JWE by default. Configure
the trusted PRS and the expected recipient in `app.conf`:

```ini
[pseudonym]
signing_expected = True

# Replace these values with your PRS settings.
jwks_url = https://prs.example/.well-known/jwks
expected_issuer = https://prs.example
expected_audience = oin:00000099000000001000
# Optional TLS configuration for this JWKS endpoint:
# verify_ca = secrets/prs-ca.crt
# cert_path = secrets/prs-client.crt
# key_path = secrets/prs-client.key
```

`expected_issuer` and `expected_audience` must match the PRS-issued JWT. Enable
`jwt_signing.enabled = True` in the PRS and use its complete JWKS URL over HTTPS.

TLS uses the standard CA trust store by default. Use `verify_ca` for a custom CA
bundle and `cert_path`/`key_path` for mutual TLS. A combined certificate/private-key
PEM needs only `cert_path`.

JWKS keys are cached per worker for 300 seconds (5 minutes), then refreshed on the
next verification or health check. Publish new keys at least 5 minutes before
using them.

For legacy unsigned JSON, set `signing_expected = False`; JWKS settings are then
optional and unused. **This disables signature verification.** The JWE must have
`cty = JWT` in signed mode or `cty = application/json` in unsigned mode.
`hsm_api.mock = True` mocks only HSM operations, not signature verification.
