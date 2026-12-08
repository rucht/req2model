# Two images from one file:
#   runtime  the application only:   docker build --target runtime -t req2model .
#                                    docker run --rm req2model "The pump shall have a flow rate." --format sysml
#   test     plus the dev tools:     docker build --target test -t req2model-test .
#                                    docker run --rm req2model-test
# Base image and uv are pinned by version; pin the base image by digest as well
# once it is built inside a controlled registry.

FROM python:3.12-slim AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app
RUN useradd --create-home app && chown app /app
USER app

# Dependencies first: this layer is reused until uv.lock changes.
COPY --chown=app pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-install-project

# Then the code, which changes more often.
COPY --chown=app README.md ./
COPY --chown=app src ./src
RUN uv sync --locked --no-dev
ENTRYPOINT ["python", "-m", "req2model"]

FROM runtime AS test
COPY --chown=app evals ./evals
COPY --chown=app tests ./tests
RUN uv sync --locked
ENTRYPOINT []
CMD ["sh", "-c", "pytest -q && python -m evals.run --baseline evals/baseline.json"]
