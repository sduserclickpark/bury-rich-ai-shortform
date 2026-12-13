"""4·5단계: 숫자·그래프 애니메이션(Remotion)과 HTML 화면 → MP4(HyperFrames).

둘 다 Node.js 프로그램이며 `motion/` 폴더에 들어 있다(설치: scripts/setup_video_tools.sh).
설치되지 않은 서버에서는 available()=False 를 돌려주고, 앱의 다른 기능에는 영향이 없다.

데이터 원칙: 카드에 들어가는 숫자는 고객·운영자가 준 값만 쓴다. 출처(source)를 반드시 적고,
화면 하단에 '출처: ...' 로 표시한다. 확인 불가 숫자는 value=None 으로 두면 큰 숫자를 그리지 않는다.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .. import config

HF_TEMPLATE = "hyperframes/stat-card"
REMOTION_ENTRY = "remotion/src/index.ts"


class MotionError(RuntimeError):
    pass


def _bin(name: str) -> Path:
    return config.MOTION_DIR / "node_modules" / ".bin" / name


def available() -> dict:
    node = shutil.which("node")
    return {
        "node": bool(node),
        "remotion": bool(node) and _bin("remotion").exists(),
        "hyperframes": bool(node) and _bin("hyperframes").exists(),
        "setup": "bash scripts/setup_video_tools.sh",
    }


def validate_card(card: dict) -> dict:
    """카드 데이터를 점검·정리한다. 잘못되면 ValueError."""
    title = str(card.get("title") or "").strip()
    if not title:
        raise ValueError("제목(title)을 적어 주세요.")
    source = str(card.get("source") or "").strip()
    if not source:
        raise ValueError("숫자의 출처(source)를 적어 주세요. 예: '매장 POS 11월 매출'. 출처 없는 숫자는 쓰지 않습니다.")
    value = card.get("value")
    if value is not None:
        try:
            value = float(value)
        except (TypeError, ValueError):
            raise ValueError("value 는 숫자이거나 비워 두어야 합니다.")
    bars = []
    for b in card.get("bars") or []:
        try:
            bars.append({"label": str(b["label"])[:20], "value": float(b["value"])})
        except (KeyError, TypeError, ValueError):
            raise ValueError("bars 는 [{'label': '1월', 'value': 120}, ...] 형식이어야 합니다.")
    if len(bars) > 6:
        raise ValueError("막대는 최대 6개까지 넣을 수 있습니다.")
    if value is None and not bars:
        raise ValueError("큰 숫자(value)나 막대(bars) 중 하나는 있어야 합니다.")
    duration = float(card.get("duration") or 5)
    if not 2 <= duration <= 30:
        raise ValueError("길이(duration)는 2~30초여야 합니다.")
    note = str(card.get("note") or "").strip()
    return {
        "title": title[:60],
        "value": value,
        "prefix": str(card.get("prefix") or "")[:5],
        "suffix": str(card.get("suffix") or "")[:5],
        "decimals": max(0, min(2, int(card.get("decimals") or 0))),
        "bars": bars,
        "note": (note + " · " if note else "") + f"출처: {source}",
        "duration": duration,
    }


def _env() -> dict:
    env = dict(os.environ)
    if config.CHROME_PATH:
        env.setdefault("PRODUCER_HEADLESS_SHELL_PATH", config.CHROME_PATH)
    env.setdefault("HYPERFRAMES_SKIP_SKILLS", "1")
    return env


def _run(cmd: list[str], timeout: int = 900) -> None:
    p = subprocess.run(cmd, cwd=config.MOTION_DIR, capture_output=True, text=True, timeout=timeout, env=_env())
    if p.returncode != 0:
        tail = "\n".join((p.stderr or p.stdout).strip().splitlines()[-15:])
        raise MotionError(f"렌더링 실패: {Path(cmd[0]).name}\n{tail}")


def _font_file() -> Path | None:
    f = Path(config.FONT_FILE)
    return f if f.exists() else None


def render_stat_card_remotion(card: dict, out: str | Path) -> Path:
    """숫자가 올라가고 막대그래프가 자라는 세로 영상(Remotion)."""
    if not available()["remotion"]:
        raise MotionError("Remotion 이 설치되어 있지 않습니다. scripts/setup_video_tools.sh 를 실행하세요.")
    data = validate_card(card)
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        public = Path(tmp) / "public"
        public.mkdir()
        if _font_file():
            shutil.copy(_font_file(), public / "font.ttf")
        props = Path(tmp) / "props.json"
        props.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        cmd = [str(_bin("remotion")), "render", REMOTION_ENTRY, "StatCard", str(out),
               f"--props={props}", f"--public-dir={public}", "--log=error"]
        if config.CHROME_PATH:
            cmd.append(f"--browser-executable={config.CHROME_PATH}")
        _run(cmd)
    if not out.exists():
        raise MotionError("Remotion 이 파일을 만들지 못했습니다.")
    return out


def build_hyperframes_card(card: dict, project_dir: str | Path) -> Path:
    """HyperFrames 용 HTML 프로젝트를 만든다(렌더 전 단계, 테스트 가능)."""
    data = validate_card(card)
    project_dir = Path(project_dir)
    if project_dir.exists():
        shutil.rmtree(project_dir)
    shutil.copytree(config.MOTION_DIR / HF_TEMPLATE, project_dir)
    if _font_file():
        shutil.copy(_font_file(), project_dir / "font.ttf")
    html = (project_dir / "index.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    dur = f"{data['duration']:g}"
    html = html.replace("__DURATION__", dur).replace("__CARD_JSON__", payload)
    (project_dir / "index.html").write_text(html, encoding="utf-8")
    return project_dir


def render_html(project_dir: str | Path, out: str | Path) -> Path:
    """HTML 화면(HyperFrames 프로젝트 폴더)을 그대로 MP4 로 만든다."""
    if not available()["hyperframes"]:
        raise MotionError("HyperFrames 가 설치되어 있지 않습니다. scripts/setup_video_tools.sh 를 실행하세요.")
    project_dir = Path(project_dir).resolve()
    if not (project_dir / "index.html").exists():
        raise ValueError("폴더 안에 index.html 이 필요합니다.")
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    _run([str(_bin("hyperframes")), "render", str(project_dir), "-o", str(out), "--quiet"])
    if not out.exists():
        raise MotionError("HyperFrames 가 파일을 만들지 못했습니다.")
    return out


def render_stat_card_html(card: dict, out: str | Path) -> Path:
    """같은 숫자·그래프 카드를 HTML(HyperFrames)로 만든다."""
    with tempfile.TemporaryDirectory() as tmp:
        proj = build_hyperframes_card(card, Path(tmp) / "card")
        return render_html(proj, out)
