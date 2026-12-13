"""숏폼 5단계 도구를 한 줄 명령으로 쓰는 창구. 클로드 코드가 이 명령들을 이어서 실행한다.

  python -m app.studio_cli check
  python -m app.studio_cli fetch URL --permission "허락 내용" [--out DIR]       # 1. yt-dlp
  python -m app.studio_cli cut IN OUT --start 3 --end 8                        # 2. FFmpeg 자르기
  python -m app.studio_cli concat OUT IN1 IN2 [IN3 ...]                        # 2. FFmpeg 붙이기
  python -m app.studio_cli loudnorm IN OUT                                     # 2. FFmpeg 소리 크기
  python -m app.studio_cli subs IN OUT.srt [--burn OUT.mp4]                    # 3. Whisper 자막
  python -m app.studio_cli stat-card CARD.json OUT.mp4 [--engine remotion|html] # 4·5. 숫자·그래프
  python -m app.studio_cli html2mp4 PROJECT_DIR OUT.mp4                        # 5. HTML → MP4

결과는 항상 JSON 한 줄로 출력한다({"ok": true, ...} 또는 {"ok": false, "error": "..."}).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path


def _out(obj: dict) -> int:
    print(json.dumps(obj, ensure_ascii=False))
    return 0 if obj.get("ok") else 1


def cmd_check(_a) -> dict:
    from . import config
    from .services import asr, motion
    try:
        import yt_dlp  # noqa: F401
        ytdlp = True
    except ImportError:
        ytdlp = False
    try:
        import faster_whisper  # noqa: F401
        whisper = True
    except ImportError:
        whisper = False
    m = motion.available()
    tools = {
        "1_yt_dlp": ytdlp,
        "2_ffmpeg": bool(shutil.which("ffmpeg")),
        "3_whisper": whisper and bool(config.WHISPER_MODEL),
        "4_remotion": m["remotion"],
        "5_hyperframes": m["hyperframes"],
    }
    return {"ok": all(tools.values()), "tools": tools, "whisper_model": config.WHISPER_MODEL,
            "asr": asr.status(), "setup": m["setup"]}


def cmd_fetch(a) -> dict:
    from .services import fetcher
    r = fetcher.fetch(a.url, a.permission, Path(a.out) if a.out else None)
    return {"ok": True, **r}


def cmd_cut(a) -> dict:
    from .services import clipkit
    return {"ok": True, "path": str(clipkit.cut(a.src, a.out, a.start, a.end))}


def cmd_concat(a) -> dict:
    from .services import clipkit
    return {"ok": True, "path": str(clipkit.concat(a.srcs, a.out))}


def cmd_loudnorm(a) -> dict:
    from .services import clipkit
    return {"ok": True, "path": str(clipkit.normalize_loudness(a.src, a.out))}


def cmd_subs(a) -> dict:
    from . import config
    from .services import asr, clipkit
    r = asr.write_srt(a.src, a.out)
    if r["ok"] and a.burn:
        r["burned"] = str(clipkit.burn_subtitles(a.src, a.out, a.burn, config.FONT_NAME, config.FONT_DIR))
    return r


def cmd_stat_card(a) -> dict:
    from .services import motion
    card = json.loads(Path(a.card).read_text(encoding="utf-8"))
    if a.engine == "remotion":
        p = motion.render_stat_card_remotion(card, a.out)
    else:
        p = motion.render_stat_card_html(card, a.out)
    return {"ok": True, "path": str(p), "engine": a.engine}


def cmd_html2mp4(a) -> dict:
    from .services import motion
    return {"ok": True, "path": str(motion.render_html(a.project, a.out))}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m app.studio_cli", description="숏폼 5단계 도구")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="5개 도구 설치 상태 확인").set_defaults(fn=cmd_check)

    s = sub.add_parser("fetch", help="1. 허락받은 참고 영상 내려받기(yt-dlp)")
    s.add_argument("url")
    s.add_argument("--permission", required=True, help="허락 기록(누가·언제·어떻게)")
    s.add_argument("--out")
    s.set_defaults(fn=cmd_fetch)

    s = sub.add_parser("cut", help="2. 구간 자르기")
    s.add_argument("src"); s.add_argument("out")
    s.add_argument("--start", type=float, required=True); s.add_argument("--end", type=float, required=True)
    s.set_defaults(fn=cmd_cut)

    s = sub.add_parser("concat", help="2. 여러 영상 붙이기(세로 1080x1920)")
    s.add_argument("out"); s.add_argument("srcs", nargs="+")
    s.set_defaults(fn=cmd_concat)

    s = sub.add_parser("loudnorm", help="2. 소리 크기 맞추기(-14 LUFS)")
    s.add_argument("src"); s.add_argument("out")
    s.set_defaults(fn=cmd_loudnorm)

    s = sub.add_parser("subs", help="3. 말소리 → SRT 자막(Whisper)")
    s.add_argument("src"); s.add_argument("out")
    s.add_argument("--burn", help="자막을 입힌 영상도 저장할 경로")
    s.set_defaults(fn=cmd_subs)

    s = sub.add_parser("stat-card", help="4·5. 숫자·그래프 애니메이션")
    s.add_argument("card", help="카드 JSON 파일(title, value, bars, source ...)")
    s.add_argument("out")
    s.add_argument("--engine", choices=["remotion", "html"], default="remotion")
    s.set_defaults(fn=cmd_stat_card)

    s = sub.add_parser("html2mp4", help="5. HTML 화면 → MP4(HyperFrames)")
    s.add_argument("project", help="index.html 이 있는 폴더"); s.add_argument("out")
    s.set_defaults(fn=cmd_html2mp4)
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        return _out(a.fn(a))
    except Exception as e:  # 운영자가 읽을 수 있게 한 줄로
        return _out({"ok": False, "error": str(e), "type": type(e).__name__})


if __name__ == "__main__":
    sys.exit(main())
