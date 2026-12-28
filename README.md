[![Build](https://github.com/public-people/zanews/actions/workflows/build.yml/badge.svg)](https://github.com/public-people/zanews/actions/workflows/build.yml)

South African News Archive
===============================

Project Layout
--------------

### Docker

The development Compose configuration bind-mounts the source directory into `/app`. The Dockerfile accepts `USER_ID` and `GROUP_ID` build arguments so the container user can match the host user and avoid file-permission errors:

    USER_ID=$(id -u) GROUP_ID=$(id -g) docker-compose up --build

The production image defaults to an unprivileged UID/GID of 1001 and collects static files during the image build.

### Django

Apps go in the project directory `zanews`.

### Python

Dependencies are managed with [uv](https://docs.astral.sh/uv/) in `pyproject.toml` and `uv.lock`. Commit both files when dependencies change.

    uv sync --group dev
    uv run python manage.py check

Add a runtime dependency with `uv add <package>`, or a test/development dependency with `uv add --group dev <package>`.

### Javascript and CSS

JavaScript and CSS are plain files in `zanews/static/`, referenced with Django's `{% static %}` template tag. There is no Node.js build step.

Development setup
-----------------

Start PostgreSQL and the application:

    docker-compose up --build

In another shell, wait for PostgreSQL and apply migrations:

    docker-compose run --rm web bin/wait-for-postgres.sh
    docker-compose run --rm web python manage.py migrate

If you need to destroy and recreate your dev setup, for example after switching to a branch with an incompatible database schema, run the following and then repeat the steps above:

    docker-compose down --volumes

Running tests
-------------

Collect static files and run the tests:

    docker-compose run --rm web python manage.py collectstatic --noinput
    docker-compose run --rm web python manage.py test

Tests might fail to connect to the database if the docker-compose `db` service was not running and ready. Check the logs for the `db` service and run the tests again.

Settings
--------

Undefined settings result in exceptions at startup to let you know they are not configured properly. This prevents defaults from accidentally enabling analytics or connecting to the production database in development.

| Key | Default | Type | Description |
|-----|---------|------|-------------|
| `DATABASE_URL` | undefined | String | `postgresql://user:password@hostname/dbname` style URL |
| `DJANGO_DEBUG_TOOLBAR` | False | Boolean | Set to `True` to enable the Django Debug toolbar; never enable it on a public server. |
| `DJANGO_SECRET_KEY` | undefined | String | Set this to something secret and unguessable in production. It secures cookies and other cryptographic signing. |
| `TAG_MANAGER_CONTAINER_ID` | undefined | String | [Google Tag Manager](tagmanager.google.com) container ID. Required unless `TAG_MANAGER_ENABLED` is `False`. |
| `TAG_MANAGER_ENABLED` | `True` | Boolean | Set to `False` to disable Tag Manager snippets, for example in development or a sandbox. |
