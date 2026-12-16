# Multi-stage build following the DiamondLightSource python-copier-template
# pattern (as used by eiger-correction): build a locked venv with uv, then copy
# only the managed Python and the venv into a slim runtime image.

FROM ghcr.io/diamondlightsource/ubuntu-devcontainer:resolute AS developer

# The build stage installs the project into a venv
FROM developer AS build

WORKDIR /app
# The whole context, including .git, is copied: hatch-vcs derives the version
# from the git history.
COPY . /app
RUN chmod o+wrX .

# Install Python in a known location so it can be copied into the runtime stage
ENV UV_PYTHON_INSTALL_DIR=/python \
    UV_PROJECT_ENVIRONMENT=/app/.venv

# Python 3.12 is the oldest supported version and the one CI lints with
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable --no-dev --managed-python --python 3.12

# The runtime stage copies the built venv into a minimal image
FROM ubuntu:resolute AS runtime

COPY --from=build /python /python
COPY --from=build /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH

# vaxadium ships several console scripts (vxdm-run, vxdm-dls, vxdm-init,
# vxdm-schema, vxdm-atom_density), so there is no single entrypoint: workflow
# steps name the command they need.
CMD ["vxdm-run", "--help"]
