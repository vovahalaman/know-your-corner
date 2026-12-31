# What runs online: the page and the server in one package.
FROM node:22-slim AS page
WORKDIR /page
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
# Without the font files the page would go online in another font.
RUN test -f public/fonts/gothampro.woff2
# The law requires a contact address on the privacy page.
RUN grep -q "CONTACT = '.*@" src/Legal.tsx
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.14-trixie-slim
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --compile-bytecode
COPY data/*.json data/
COPY know_your_corner know_your_corner
COPY --from=page /page/dist frontend/dist
USER nobody
# proxy-headers: Google Cloud receives the https request, and Google login needs to know it was https.
CMD exec .venv/bin/uvicorn know_your_corner.api:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips '*'
