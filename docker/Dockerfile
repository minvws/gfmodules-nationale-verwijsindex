# syntax=docker/dockerfile:1

ARG PYTHON_VERSION=3.14
ARG SERVICE

FROM python:${PYTHON_VERSION}-slim AS base
ARG NEW_UID=1000
ARG NEW_GID=1000
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    POETRY_VERSION=2.3.4 \
    VIRTUAL_ENV=/opt/app/docker-venv
ENV PATH="${VIRTUAL_ENV}/bin:$PATH"
RUN groupadd --system app --gid="${NEW_GID}" && \
    adduser --disabled-password --gecos "" --uid "${NEW_UID}" --gid "${NEW_GID}" app && \
    apt-get update && \
    apt-get upgrade -y && \
    apt-get install -y --no-install-recommends curl libssl3 openssl && \
    rm -rf /var/lib/apt/lists/*

FROM base AS builder
RUN apt-get update && \
    apt-get install -y --no-install-recommends build-essential ca-certificates git libssl-dev pkg-config && \
    rm -rf /var/lib/apt/lists/* && \
    /usr/local/bin/python -m venv "${VIRTUAL_ENV}" && \
    /usr/local/bin/python -m pip install "poetry==${POETRY_VERSION}"

FROM builder AS liboprf
RUN apt-get update && \
    apt-get install -y --no-install-recommends libsodium-dev && \
    git clone --depth 1 --branch v0.9.4 https://github.com/stef/liboprf.git /liboprf && \
    make -C /liboprf/src && \
    mkdir /liboprf/lib && \
    cp /liboprf/src/lib*.so /liboprf/src/noise_xk/lib*.so /liboprf/lib/

FROM builder AS dependencies
ARG SERVICE
ENV POETRY_VIRTUALENVS_CREATE=false \
    POETRY_CACHE_DIR=/tmp/poetry-cache
COPY libs/ /repo/libs/
WORKDIR /repo/services/${SERVICE}
COPY services/${SERVICE}/pyproject.toml services/${SERVICE}/poetry.lock ./
RUN --mount=type=cache,target=/tmp/poetry-cache \
    /usr/local/bin/poetry install --no-root --no-interaction --only main

FROM dependencies AS dev-dependencies
RUN --mount=type=cache,target=/tmp/poetry-cache \
    /usr/local/bin/poetry install --no-root --no-interaction

FROM base AS base-nvi
RUN apt-get update && \
    apt-get install -y --no-install-recommends postgresql-client && \
    rm -rf /var/lib/apt/lists/*
ENV SERVICE_PACKAGE=nvi
EXPOSE 8501

FROM base AS base-crypto-service
RUN apt-get update && \
    apt-get install -y --no-install-recommends libsodium23 && \
    rm -rf /var/lib/apt/lists/*
COPY --from=liboprf /liboprf/lib/ /usr/local/lib/
RUN ldconfig
ENV SERVICE_PACKAGE=nvi_crypto
EXPOSE 8577

FROM base AS base-beheer-api
ENV SERVICE_PACKAGE=nvi_beheer
EXPOSE 8502

FROM base-${SERVICE} AS dev
ARG SERVICE
COPY --from=dev-dependencies --chown=app:app ${VIRTUAL_ENV} ${VIRTUAL_ENV}
COPY --chmod=755 docker/init.sh /docker-entrypoint.sh
USER app
WORKDIR /repo/services/${SERVICE}
CMD ["/docker-entrypoint.sh"]

FROM base-${SERVICE} AS runtime
ARG SERVICE
ARG standalone=false
ARG RELEASE_VERSION=dev
ARG GIT_SHA=unknown
WORKDIR /src
COPY --from=dependencies --chown=app:app ${VIRTUAL_ENV} ${VIRTUAL_ENV}
COPY --chown=app:app libs/ /repo/libs/
COPY --chown=app:app services/${SERVICE}/ /src/
COPY --chmod=755 docker/init.sh docker/init-standalone.sh /usr/local/bin/
RUN rm -rf "${VIRTUAL_ENV}"/bin/pip* "${VIRTUAL_ENV}"/lib/python*/site-packages/pip \
        "${VIRTUAL_ENV}"/lib/python*/site-packages/pip-*.dist-info pyproject.toml poetry.lock && \
    /usr/local/bin/python -m pip uninstall -y pip && \
    echo "{\"version\": \"${RELEASE_VERSION}\", \"git_ref\": \"${GIT_SHA}\"}" > version.json && \
    chown app:app /src version.json && \
    if [ "${standalone}" = "true" ]; then script=init-standalone.sh; else script=init.sh; fi && \
    ln -s "/usr/local/bin/${script}" /docker-entrypoint.sh
USER app
CMD ["/docker-entrypoint.sh"]
