---
name: shortform-5steps
description: 숏폼 5단계(가져오기 yt-dlp → 다듬기 FFmpeg → 자막 Whisper → 숫자·그래프 Remotion → HTML→MP4 HyperFrames)를 이어서 처리할 때 사용. "참고 영상 가져와", "자르고 붙여", "소리 맞춰", "자막 만들어", "숫자 올라가는 화면", "그래프 영상", "HTML을 영상으로" 같은 요청에 쓴다.
---

# 숏폼 5단계 도구

모든 명령은 프로젝트 최상위 폴더에서 `python -m app.studio_cli ...` 로 실행하고, 결과는 JSON 한 줄
(`{"ok": true, ...}` / `{"ok": false, "error": "..."}`)이다. 운영자에게는 한국어로 쉽게 보고한다.

## 0. 먼저 상태 확인
```
python -m app.studio_cli check
```
`tools` 중 false 가 있으면 `bash scripts/setup_video_tools.sh` 를 실행한다.

## 1. 가져오기 — yt-dlp (허락받은 영상만)
```
python -m app.studio_cli fetch "<영상 주소>" --permission "<누가·언제·어떻게 허락했는지>"
```
- 허락 기록 없이 실행하지 않는다. 운영자에게 허락 내용을 물어서 그대로 적는다. 지어내지 않는다.
- 결과 파일은 `DATA_DIR/references/fetched/` 에, 허락 기록은 같은 이름의 `.permission.json` 에 저장된다.
- 가져온 영상은 참고·분석용이다. 고객 영상에 원본을 넣지 않는다.

## 2. 다듬기 — FFmpeg
```
python -m app.studio_cli cut IN.mp4 OUT.mp4 --start 3 --end 8
python -m app.studio_cli concat OUT.mp4 A.mp4 B.mp4 C.mp4     # 세로 1080x1920 으로 통일
python -m app.studio_cli loudnorm IN.mp4 OUT.mp4              # -14 LUFS (쇼츠 권장)
```

## 3. 자막 — Whisper (무료, 서버 CPU)
```
python -m app.studio_cli subs IN.mp4 OUT.srt --burn OUT_with_subs.mp4
```
- 음성 인식이 안 되면 `ok:false` 로 끝나고 파일을 만들지 않는다. 가짜 자막을 쓰지 않는다.
- 첫 실행 때 모델을 huggingface.co 에서 한 번 내려받는다.

## 4·5. 숫자·그래프 움직이기 — Remotion / HyperFrames
카드 JSON 예시(`card.json`):
```json
{"title": "11월 방문객", "value": 3200, "suffix": "명",
 "bars": [{"label": "10월", "value": 2400}, {"label": "11월", "value": 3200}],
 "source": "매장 POS 11월 집계", "duration": 5}
```
```
python -m app.studio_cli stat-card card.json OUT.mp4                 # Remotion
python -m app.studio_cli stat-card card.json OUT.mp4 --engine html   # HyperFrames
```
- `source`(출처)는 필수다. 고객·운영자가 준 숫자만 쓴다. 모르는 값은 `"value": null` 로 둔다.
- 화면 하단에 "출처: ..." 가 자동으로 표시된다.

## 5. HTML 화면 → MP4 — HyperFrames
```
python -m app.studio_cli html2mp4 <index.html 이 있는 폴더> OUT.mp4
```
- 직접 HTML 을 만들 땐 `motion/hyperframes/stat-card/index.html` 을 본보기로 삼는다.
  `data-composition-id`, `data-start`, `data-duration`, `window.__timelines["main"]` 규칙을 지킨다.
- 외부 인터넷(CDN) 대신 같은 폴더의 파일(`gsap.min.js` 등)을 쓴다.

## 이어서 처리하는 순서(예)
1. fetch 로 허락받은 참고 영상 가져오기 → 패턴 분석(`benchmark.py`)
2. 고객 원본을 cut → concat → loudnorm
3. subs 로 SRT 만들고 --burn 으로 입히기
4. stat-card 로 숫자 장면 만들고 concat 으로 이어 붙이기
5. 마지막에 loudnorm 한 번 더
