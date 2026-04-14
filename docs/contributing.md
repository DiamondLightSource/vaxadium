# Contributing

## Development environment

Vaxadium uses a [Dev Container](https://containers.dev/) with `uv` for project management.
Open the repo in VS Code and choose **Reopen in Container** — this installs all dependencies automatically via:

```sh
uv sync --group testing --group style
```

If you prefer not to use the Dev Container, install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run the same command manually from the repo root.

## Running tests

```sh
uv run --group testing pytest
```

With coverage (matching CI):

```sh
uv run --group testing pytest --cov-report=term-missing --cov-config=pyproject.toml --cov=vaxadium --cov=tests
```

## Making a release

1. Update `HISTORY.rst` with the changes for the new version.
2. Create and push a git tag — the `deploy-release` GitHub Actions workflow will build and publish to PyPI automatically:

```sh
git tag v<version>
git push origin v<version>
```
