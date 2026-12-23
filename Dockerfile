# Dedicated worker image; not a free Render web-service blueprint.
FROM node:22-bookworm-slim AS node-runtime
FROM python:3.12-slim-trixie
COPY --from=node-runtime /usr/local/bin/node /usr/local/bin/node
COPY --from=node-runtime /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
RUN apt-get update && apt-get install -y --no-install-recommends git ffmpeg blender ca-certificates libnss3 libatk1.0-0t64 libatk-bridge2.0-0t64 libcups2t64 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2t64 fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
RUN useradd -m studio
WORKDIR /app
COPY --chown=studio:studio . /app
USER studio
RUN ./bootstrap.sh
EXPOSE 8765
ENV STUDIO_BIND_HOST=0.0.0.0 STUDIO_ALLOW_REMOTE=1 STUDIO_PORT=8765
# Must provide a strong STUDIO_WORKER_TOKEN, HTTPS reverse proxy, and explicit trusted origins.
CMD ["./run-web.sh"]
