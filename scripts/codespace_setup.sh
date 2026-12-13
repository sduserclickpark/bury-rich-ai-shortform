#!/bin/bash
# GitHub Codespaces(무료 테스트 환경) 최초 1회 설치
set -e
sudo apt-get update
sudo apt-get install -y --no-install-recommends ffmpeg fonts-nanum chromium
pip install --no-cache-dir -r requirements.txt
# 숫자·그래프 애니메이션(Remotion, HyperFrames)
(cd motion && npm ci --no-audit --no-fund)
