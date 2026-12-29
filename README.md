# Nationale Verwijs Index (NVI)

This repository holds all services of the Nationale Verwijs Index (NVI). The NVI is part of the
'Generieke Functies, lokalisatie en addressering' project of the Ministry of Health, Welfare and Sport
of the Dutch government.

| Folder | What it does | Port |
| --- | --- | --- |
| [services/nvi](docs/nvi/README.md) | Stores and finds referrals to health data. Owns the database | 8501 |
| [services/crypto-service](docs/crypto-service/README.md) | Decrypts and hashes pseudonyms through the HSM | 8577 |
| [services/beheer-api](docs/beheer-api/README.md) | Manages organizations, clients and certificates | 8502 |
| libs/nvi-shared | Code used by more than one service | |

## Rules

- A service never imports another service, only `nvi_shared`.
- Code moves to `nvi_shared` when at least two services use it.
- `nvi_shared` never imports from a service.
- Each service has its own `pyproject.toml` and `poetry.lock`. After changing the dependencies of `nvi_shared`,
  run `poetry lock` in the library and in every service.
- Database migrations live in `services/nvi/sql`, including those for the `admin` tables of the beheer API.
  Never change a migration that has been released.

## Getting started

Start all services with Docker. On first start each service creates an `app.conf` from `app.conf.example`.

```bash
make container-build
make up
```

Start one service, with the services it needs:

```bash
make up SERVICE=beheer-api
```

To work without Docker you need Python 3.14 and Poetry. The crypto service also needs
[liboprf](https://github.com/stef/liboprf) v0.9.4 and libsodium.

```bash
make install
make check
make check SERVICE=nvi
```

Run `make help` for all commands.

## Images

One Dockerfile builds every image. Build a production image with:

```bash
docker build -f docker/Dockerfile --build-arg SERVICE=nvi -t nvi .
```

The NVI image runs the migrations when it starts. Add `--build-arg standalone=true` for an image that never migrates
and requires a mounted `app.conf`.

## Releases

One tag, such as `v0.3.0`, is the version of all three images. A tag must be higher than v0.2.9, the last release
of the separate NVI repository. CI builds and scans the images but does not push them yet.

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
