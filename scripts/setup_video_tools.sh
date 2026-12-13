#!/usr/bin/env bash
# 숏폼 5단계 도구 설치: yt-dlp · FFmpeg · Whisper · Remotion · HyperFrames
# 사용: bash scripts/setup_video_tools.sh   (프로젝트 최상위 폴더에서)
set -euo pipefail
cd "$(dirname "$0")/.."

echo "[1/4] 파이썬 도구 (yt-dlp, faster-whisper)"
pip install -q -r requirements.txt

echo "[2/4] FFmpeg, 한글 글꼴"
if ! command -v ffmpeg >/dev/null || [ ! -d /usr/share/fonts/truetype/nanum ]; then
  if command -v apt-get >/dev/null; then
    (apt-get install -y ffmpeg fonts-nanum >/dev/null 2>&1) || (apt-get update >/dev/null && apt-get install -y ffmpeg fonts-nanum >/dev/null)
  else
    echo "  ffmpeg 과 나눔 글꼴을 직접 설치해 주세요."
  fi
fi

echo "[3/4] Node.js 도구 (Remotion, HyperFrames)"
if ! command -v node >/dev/null; then
  echo "  Node.js 20 이상이 필요합니다. https://nodejs.org 에서 설치 후 다시 실행하세요."; exit 1
fi
(cd motion && npm ci --no-audit --no-fund)

echo "[4/4] 설치 확인"
python -m app.studio_cli check || true
