"""점검 도구(voice_cli)."""

import voice_cli
from voice.fake import make_wav

SPEECH = make_wav([(800, 0), (500, 8000), (700, 0), (500, 8000)])


def test_cli_bench_and_prewarm(tmp_path, capsys, monkeypatch):
    for i in range(3):
        (tmp_path / f"{i}.wav").write_bytes(SPEECH)
    assert voice_cli.main(["bench", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert (
        "파일 3개" in out and "변환 지연" in out and "발화 속도" not in out
    )  # 가짜 STT는 글자 없음→0음절
    texts = voice_cli.fallback_texts(
        {"nodes": [{"fallback_text": "가"}, {"x": {"fallback_text": "나"}}]}
    )
    assert sorted(texts) == ["가", "나"]
    assert voice_cli.main(["prewarm", "scenarios"]) == 0  # 가짜 TTS라 캐시 없음 안내
    assert "캐시가 꺼져" in capsys.readouterr().out


def test_voice_cli_with_fake_providers(tmp_path, capsys):
    wav = tmp_path / "in.wav"
    wav.write_bytes(make_wav([(500, 0), (400, 8000)]))
    assert voice_cli.main(["stt", str(wav)]) == 0
    assert '"voiced": true' in capsys.readouterr().out
    out = tmp_path / "out.wav"
    assert voice_cli.main(["tts", "안녕하세요", str(out), "--speed", "0.8"]) == 0
    assert out.stat().st_size > 44
