"""1단계: 허락받은 참고(레퍼런스) 영상 가져오기 — yt-dlp (무료).

규칙
- 영상 주인에게 사용 허락을 받은 경우에만 내려받는다. 허락 내용(누가, 언제, 어떻게)을
  `permission` 에 반드시 적어야 하며, 비어 있으면 내려받지 않는다.
- 내려받은 파일 옆에 `<파일명>.permission.json` 으로 허락 기록을 함께 남긴다.
- 내려받은 영상은 분석·참고용이다. 고객 영상에 그대로 넣지 않는다.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .. import config

MIN_PERMISSION_LEN = 5


class PermissionRequired(ValueError):
    pass


def check_permission(permission: str | None) -> str:
    note = (permission or "").strip()
    if len(note) < MIN_PERMISSION_LEN:
        raise PermissionRequired(
            "허락 기록이 없습니다. 영상 주인에게 받은 허락 내용(예: '2026-12-01 @채널명 DM으로 참고용 사용 허락')을 적어 주세요."
        )
    return note


def _safe(name: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣._-]+", "_", name)[:80] or "video"


def fetch(url: str, permission: str, out_dir: Path | None = None, *, _ydl_cls=None) -> dict:
    """허락받은 영상을 MP4 로 내려받는다. 반환: {path, permission_path, title, uploader, duration, url}"""
    note = check_permission(permission)
    if not re.match(r"^https?://", url or ""):
        raise ValueError("영상 주소(http/https)를 확인해 주세요.")
    out_dir = Path(out_dir or (config.REFERENCE_DIR / "fetched"))
    out_dir.mkdir(parents=True, exist_ok=True)

    if _ydl_cls is None:
        from yt_dlp import YoutubeDL as _ydl_cls  # 지연 import: 설치 안 된 환경에서도 앱은 켜진다

    opts = {
        "format": "bv*[height<=1920][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b",
        "merge_output_format": "mp4",
        "outtmpl": str(out_dir / "%(extractor)s_%(id)s.%(ext)s"),
        "noplaylist": True,
        "max_filesize": config.FETCH_MAX_MB * 1024 * 1024,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
    }
    with _ydl_cls(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = Path(ydl.prepare_filename(info)).with_suffix(".mp4")
    if not path.exists():
        raise RuntimeError("내려받기는 끝났지만 MP4 파일을 찾지 못했습니다.")

    record = {
        "url": url,
        "permission": note,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "title": info.get("title"),
        "uploader": info.get("uploader") or info.get("channel"),
        "duration": info.get("duration"),
        "purpose": "참고·분석용 (고객 영상에 원본 삽입 금지)",
    }
    perm_path = path.with_name(_safe(path.stem) + ".permission.json")
    perm_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"path": str(path), "permission_path": str(perm_path), **record}
