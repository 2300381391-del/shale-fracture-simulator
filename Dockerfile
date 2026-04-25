FROM python:3.12-slim AS python-base
WORKDIR /app
COPY requirements.txt pyproject.toml README.md ./
COPY simulator ./simulator
RUN pip install --no-cache-dir -r requirements.txt

FROM node:22-slim AS web-build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html vite.config.js ./
COPY src ./src
COPY config ./config
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY --from=python-base /usr/local /usr/local
COPY --from=web-build /app/dist ./dist
COPY config ./config
COPY data ./data
COPY simulator ./simulator
COPY tests ./tests
COPY README.md LICENSE requirements.txt pyproject.toml ./
EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--directory", "dist"]
