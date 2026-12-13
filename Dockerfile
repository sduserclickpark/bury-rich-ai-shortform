# BURY RICH AI SHORTFORM STUDIO — 웹 서버 + 영상 처리 워커를 하나의 컨테이너에서 실행
# HyperFrames 는 Node.js 22.19 이상이 필요하다(데비안 기본 Node.js 는 20). 공식 Node 이미지에서 가져온다.
FROM node:22-trixie-slim AS node

FROM python:3.13-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data APP_ENV=production \
    CHROME_PATH=/usr/bin/chromium HYPERFRAMES_SKIP_SKILLS=1 REMOTION_TELEMETRY_DISABLED=1
# ffmpeg: 자르기·붙이기·소리 / chromium: 숫자·그래프 애니메이션(Remotion, HyperFrames)
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg fonts-nanum ca-certificates chromium \
 && rm -rf /var/lib/apt/lists/*

COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
 && node --version

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY motion/package.json motion/package-lock.json motion/
RUN cd motion && npm ci --omit=dev --no-audit --no-fund && npm cache clean --force
COPY . .

VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/healthz')" || exit 1
CMD ["sh", "scripts/start.sh"]
