# Nationale Verwijs Index (NVI)

This app is the implementation of the Nationale Verwijs Index (NVI) and is part of
the 'Generieke Functies, lokalisatie en addressering' project of the Ministry of Health,
Welfare and Sport of the Dutch government. This application is responsible for storing and
managing referrals of health data. Each referral creates a unique link between a pseudonymized patient,
a specific healthcare provider (identified by their URA number), and a particular care context.

## Usage

The application is a FastAPI application, so you can use the FastAPI documentation to see how to use the application.

## Getting started

You can either run the application natively or in a docker container. If you want to run the application natively you
can take a look at the initialization steps in `docker/init.sh`.

The preferred way to run the application is through docker.

Start the docker compose from gfmodules-coordination when running this app as part of the overarching
gfmodules-coordination project. For full stack setup details, see the [gfmodules development readme.](https://github.com/minvws/gfmodules-coordination?tab=readme-ov-file#generic-functions-modules-generieke-functies-modules)

If you run Linux, make sure you export your user ID and group ID to synchronize permissions with the Docker user.

```bash
export NEW_UID=$(id -u)
export NEW_GID=$(id -g)
```

After this you can simply run `docker compose up`.

The application will be available at `http://localhost:8501` when the startup is completed.

## Interface Definitions

See [interface definitions](docs/interface-definitions/README.md)

## Models

```mermaid
---
title: Referral model in DB
---
erDiagram
    referrals {
        uuid id PK
        varchar pseudonym
        bpchar ura_number
        varchar source
        uuid key_id FK
        created_at timestamp 
    }
```

Explanation of fields:

- `pseudonym`: The pseudonym of the patient whose referral is being stored.
- `ura_number`: The URA number associated with healthcare provider that registered the referral.

## Docker container builds

There are two ways to build a docker container from this application. The first is the default mode created with:

```bash
    make container-build
```

This will build a docker container that will run its migrations to the database specified in app.conf.

The second mode is a "standalone" mode, where it will not run migrations, and where you must explicitly specify
an app.conf mount.

```bash
    make container-build-sa
```

Both containers only differ in their init script and the default version will usually mount its own local src directory
into the container's /src dir.

## HSM key provisioning

After database migrations, run from the application root (or `/src` in an image containing this tool):

```bash
python -m tools.provision_hsm_keys
```

Requires HSM mTLS and a database `DSN` with `SELECT`/`INSERT` on `public.keys_info`.
Reruns preserve existing keys and registrations. Missing AES/HMAC material in initialized databases
requires restoration, not regeneration.
See [the script](tools/provision_hsm_keys.py) for configuration details.

## Contribution

As stated in the [Disclaimer](#disclaimer) this project and all associated code serve solely as documentation and
demonstration purposes to illustrate potential system communication patterns and architectures.

For that reason we will only accept contributions that fit this goal. We do appreciate any effort from the
community, but because our time is limited it is possible that your PR or issue is closed without a full justification.

If you plan to make non-trivial changes, we recommend opening an issue beforehand where we can discuss your
planned changes. This increases the chance that we might be able to use your contribution
(or it avoids doing work if there are reasons why we wouldn't be able to use it).

Note that all commits should be signed using a gpg key.

When starting to introduce changes, it is important to leave user specific files such as IDE or text-editor settings
outside the repository. For this, create a local `.gitignore` file and configure git like below.

```bash
git config --global core.excludesfile ~/.gitignore
```

> [!CAUTION]
>
> ## Disclaimer
>
> This project and all associated code are currently in active development in
> preparation for the generic functions specifications. This codebase does
> **not** represent a final or normative specification and is subject to
> breaking changes. It should **not** be considered feature complete or fully
> tested.
>
> This codebase is **not** intended or designed for deployment or operation by
> third parties. **No** assurance is provided that this codebase is suitable for
> production use by any party other than the authors themselves. Any
> deployment, operation, or use of this codebase by third parties is undertaken
> at that party's own risk.
>
> The code in this repository is provided "as-is" without any warranties,
> subject to the terms and conditions of the European Union Public Licence
> (EUPL) v1.2 (see the [License](./LICENSE.md)). By using, referencing, or
> reusing any part of this code, you acknowledge that you do so entirely at your
> own risk and responsibility. The authors and maintainers assume no liability
> for any direct or indirect consequences, damages, or issues resulting from the
> use or reuse of this codebase, except to the extent provided under applicable
> law and the EUPL v1.2.
