"""5단계 도구(yt-dlp · FFmpeg · Whisper · Remotion · HyperFrames) 연결 테스트."""
import json
from pathlib import Path

import pytest

from app import studio_cli
from app.services import asr, clipkit, ffmpeg_util, fetcher, motion

CARD = {"title": "11월 방문객", "value": 3200, "suffix": "명",
        "bars": [{"label": "10월", "value": 2400}, {"label": "11월", "value": 3200}],
        "source": "테스트 값", "duration": 3}


# ---------- 1. yt-dlp ----------

class FakeYDL:
    last_opts = None

    def __init__(self, opts):
        FakeYDL.last_opts = opts
        self.tmpl = opts["outtmpl"]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url, download):
        info = {"id": "abc123", "extractor": "youtube", "ext": "mp4", "title": "참고 영상",
                "uploader": "채널", "duration": 12}
        Path(self.prepare_filename(info)).write_bytes(b"fake")
        return info

    def prepare_filename(self, info):
        return self.tmpl.replace("%(extractor)s", info["extractor"]).replace("%(id)s", info["id"]) \
            .replace("%(ext)s", info["ext"])


def test_fetch_requires_permission(tmp_path):
    with pytest.raises(fetcher.PermissionRequired):
        fetcher.fetch("https://youtu.be/abc123", "", tmp_path, _ydl_cls=FakeYDL)
    with pytest.raises(fetcher.PermissionRequired):
        fetcher.fetch("https://youtu.be/abc123", "  ok ", tmp_path, _ydl_cls=FakeYDL)


def test_fetch_saves_permission_record(tmp_path):
    r = fetcher.fetch("https://youtu.be/abc123", "2026-12-01 채널 주인 DM 허락", tmp_path, _ydl_cls=FakeYDL)
    assert Path(r["path"]).exists()
    rec = json.loads(Path(r["permission_path"]).read_text(encoding="utf-8"))
    assert rec["permission"] == "2026-12-01 채널 주인 DM 허락"
    assert rec["url"] == "https://youtu.be/abc123"
    assert FakeYDL.last_opts["noplaylist"] is True


def test_fetch_rejects_bad_url(tmp_path):
    with pytest.raises(ValueError):
        fetcher.fetch("file:///etc/passwd", "허락 받았음 12/1", tmp_path, _ydl_cls=FakeYDL)


# ---------- 2. FFmpeg ----------

def test_cut_concat_loudnorm(media_dir, tmp_path):
    src = media_dir / "clip.mp4"
    a = clipkit.cut(src, tmp_path / "a.mp4", 0, 2)
    b = clipkit.cut(src, tmp_path / "b.mp4", 9, 12)
    assert abs(ffmpeg_util.probe(a)["duration"] - 2) < 0.3
    j = clipkit.concat([a, b], tmp_path / "j.mp4")
    info = ffmpeg_util.probe(j)
    assert abs(info["duration"] - 5) < 0.4
    assert (info["width"], info["height"]) == (1080, 1920)
    n = clipkit.normalize_loudness(j, tmp_path / "n.mp4")
    assert ffmpeg_util.probe(n)["has_audio"]
    with pytest.raises(ValueError):
        clipkit.cut(src, tmp_path / "x.mp4", 5, 3)


def test_concat_fills_silence_for_mute_clip(media_dir, tmp_path):
    mute = tmp_path / "mute.mp4"
    ffmpeg_util.run(["ffmpeg", "-y", "-v", "error", "-i", str(media_dir / "ok1.mp4"), "-an", "-c:v", "copy", str(mute)])
    j = clipkit.concat([mute, media_dir / "ok2.mp4"], tmp_path / "j.mp4")
    assert ffmpeg_util.probe(j)["has_audio"]


# ---------- 3. Whisper ----------

def test_to_srt_format():
    srt = asr.to_srt([{"start": 0, "end": 1.5, "text": "안녕하세요"},
                      {"start": 61.25, "end": 3725.0, "text": " 반갑습니다 "},
                      {"start": 5, "end": 6, "text": ""}])
    assert srt.startswith("1\n00:00:00,000 --> 00:00:01,500\n안녕하세요\n")
    assert "2\n00:01:01,250 --> 01:02:05,000\n반갑습니다\n" in srt
    assert "3\n" not in srt


def test_write_srt_never_fakes(tmp_path, monkeypatch):
    monkeypatch.setattr(asr, "transcribe", lambda p: {"available": False, "segments": [], "error": "꺼짐"})
    r = asr.write_srt("x.mp4", str(tmp_path / "x.srt"))
    assert r["ok"] is False and not (tmp_path / "x.srt").exists()
    monkeypatch.setattr(asr, "transcribe", lambda p: {"available": True, "segments": [
        {"start": 0.0, "end": 1.0, "text": "테스트"}]})
    r = asr.write_srt("x.mp4", str(tmp_path / "y.srt"))
    assert r["ok"] and "테스트" in (tmp_path / "y.srt").read_text(encoding="utf-8")


def test_burn_subtitles(media_dir, tmp_path):
    srt = tmp_path / "s.srt"
    srt.write_text(asr.to_srt([{"start": 0, "end": 2, "text": "자막 테스트"}]), encoding="utf-8")
    from app import config
    out = clipkit.burn_subtitles(media_dir / "ok1.mp4", srt, tmp_path / "b.mp4", config.FONT_NAME, config.FONT_DIR)
    assert ffmpeg_util.probe(out)["duration"] > 2


# ---------- 4·5. Remotion / HyperFrames ----------

def test_validate_card_requires_source_and_data():
    with pytest.raises(ValueError):
        motion.validate_card({**CARD, "source": ""})
    with pytest.raises(ValueError):
        motion.validate_card({"title": "x", "source": "s"})
    c = motion.validate_card({**CARD, "value": None})
    assert c["value"] is None and c["note"].endswith("출처: 테스트 값")


def test_build_hyperframes_card_escapes(tmp_path):
    proj = motion.build_hyperframes_card({**CARD, "title": "</script><b>x"}, tmp_path / "p")
    html = (proj / "index.html").read_text(encoding="utf-8")
    assert "__CARD_JSON__" not in html and "__DURATION__" not in html
    assert "</script><b>" not in html
    assert (proj / "gsap.min.js").exists()


@pytest.mark.skipif(not motion.available()["hyperframes"], reason="HyperFrames 미설치")
def test_render_html_card(tmp_path):
    out = motion.render_stat_card_html(CARD, tmp_path / "card.mp4")
    info = ffmpeg_util.probe(out)
    assert (info["width"], info["height"]) == (1080, 1920)
    assert abs(info["duration"] - 3) < 0.3


@pytest.mark.skipif(not motion.available()["remotion"], reason="Remotion 미설치")
def test_render_remotion_card(tmp_path):
    out = motion.render_stat_card_remotion(CARD, tmp_path / "card.mp4")
    info = ffmpeg_util.probe(out)
    assert (info["width"], info["height"]) == (1080, 1920)
    assert abs(info["duration"] - 3) < 0.3


# ---------- 명령줄 창구 ----------

def test_cli_reports_json(capsys, tmp_path):
    rc = studio_cli.main(["fetch", "https://youtu.be/x", "--permission", ""])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1 and out["ok"] is False and "허락" in out["error"]
    studio_cli.main(["check"])
    out = json.loads(capsys.readouterr().out)
    assert set(out["tools"]) == {"1_yt_dlp", "2_ffmpeg", "3_whisper", "4_remotion", "5_hyperframes"}
