"""2단계: FFmpeg 로 자르기·붙이기·소리 크기 맞추기 (무료).

editor.py 의 전체 렌더링과 별개로, 클로드 코드나 운영자가 한 단계씩 쓸 수 있는 작은 도구들이다.
"""
from __future__ import annotations

from pathlib import Path

from . import ffmpeg_util

# 쇼츠·릴스 권장 음량 (editor.py 와 같은 기준)
LOUDNORM = "loudnorm=I=-14:TP=-1.5:LRA=11"
_ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart"]


def cut(src: str | Path, out: str | Path, start: float, end: float) -> Path:
    """src 의 start~end(초) 구간만 잘라 저장한다. 정확한 위치를 위해 다시 인코딩한다."""
    if start < 0 or end <= start:
        raise ValueError("끝 시간은 시작 시간보다 커야 합니다.")
    out = Path(out)
    ffmpeg_util.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-to", f"{end:.3f}",
                     "-i", str(src), *_ENC, str(out)])
    return out


def _has_audio(p: str | Path) -> bool:
    return bool(ffmpeg_util.probe(p).get("has_audio"))


def concat(srcs: list[str | Path], out: str | Path, width: int = 1080, height: int = 1920,
           fps: int = 30) -> Path:
    """여러 영상을 순서대로 붙인다. 크기·속도가 달라도 세로 화면에 맞춰 통일한다.
    소리가 없는 영상은 그 길이만큼 무음을 넣는다."""
    if len(srcs) < 2:
        raise ValueError("붙일 영상이 2개 이상 필요합니다.")
    args: list[str] = []
    fc: list[str] = []
    n = 0
    labels = []
    for i, s in enumerate(srcs):
        args += ["-i", str(s)]
        dur = ffmpeg_util.probe(s)["duration"]
        fc.append(f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                  f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},format=yuv420p[v{i}]")
        if _has_audio(s):
            fc.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo[a{i}]")
        else:
            fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{dur:.3f}[a{i}]")
        labels.append(f"[v{i}][a{i}]")
        n += 1
    fc.append(f"{''.join(labels)}concat=n={n}:v=1:a=1[v][a]")
    out = Path(out)
    ffmpeg_util.run(["ffmpeg", "-y", "-v", "error", *args, "-filter_complex", ";".join(fc),
                     "-map", "[v]", "-map", "[a]", *_ENC, str(out)])
    return out


def normalize_loudness(src: str | Path, out: str | Path) -> Path:
    """소리 크기를 쇼츠 권장 기준(-14 LUFS)으로 맞춘다. 화면은 그대로 복사한다."""
    if not _has_audio(src):
        raise ValueError("이 영상에는 소리가 없습니다.")
    out = Path(out)
    ffmpeg_util.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-c:v", "copy",
                     "-af", LOUDNORM, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                     "-movflags", "+faststart", str(out)])
    return out


def burn_subtitles(src: str | Path, srt: str | Path, out: str | Path, font_name: str = "NanumSquareRound",
                   font_dir: str | None = None) -> Path:
    """SRT 자막을 영상에 입힌다(화면에 글자로 새김)."""
    from .editor import _fesc
    style = f"FontName={font_name},FontSize=14,Outline=2,Shadow=0,MarginV=60,Alignment=2"
    vf = f"subtitles={_fesc(srt)}:force_style='{style}'"
    if font_dir:
        vf += f":fontsdir={_fesc(font_dir)}"
    out = Path(out)
    ffmpeg_util.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", vf, *_ENC, str(out)])
    return out
