"""Đọc từng câu thành file WAV. Hai cách:
- piper: chạy offline, không cần mạng, không cần key (giọng VAIS-1000, giấy phép CC BY 4.0)
- edge:  giọng Microsoft Edge (NamMinh / HoaiMy), tự nhiên hơn, cần internet
"""
import asyncio
import os
import subprocess
import wave
from pathlib import Path

from .vnnorm import normalize

MODELS_DIR = Path(os.environ.get("KETRUYEN_MODELS", Path(__file__).resolve().parent.parent / "models"))
SHERPA_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-{m}.tar.bz2"
SR = 44100

_voices = {}


def ensure_piper_model(name):
    d = MODELS_DIR / f"vits-piper-{name}"
    onnx = d / f"{name}.onnx"
    if not onnx.exists():
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        tar = MODELS_DIR / f"{name}.tar.bz2"
        subprocess.run(["curl", "-sSL", "-o", str(tar), SHERPA_URL.format(m=name)], check=True)
        subprocess.run(["tar", "xjf", str(tar), "-C", str(MODELS_DIR)], check=True)
        tar.unlink()
    return onnx


def _piper(text, out_wav, cfg):
    from piper import PiperVoice, SynthesisConfig
    m = cfg["model"]
    if m not in _voices:
        _voices[m] = PiperVoice.load(str(ensure_piper_model(m)))
    raw = str(out_wav) + ".raw.wav"
    with wave.open(raw, "wb") as wf:
        _voices[m].synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=cfg.get("length_scale", 1.0)))
    return raw


def _edge(text, out_wav, cfg):
    raw = str(out_wav) + ".raw.mp3"
    # Nếu đã có file giọng làm sẵn trên máy khác (make_voice.py) thì dùng luôn
    cache = os.environ.get("KETRUYEN_VOICE_CACHE")
    if cache:
        p = Path(cache) / Path(out_wav).parent.parent.name / (Path(out_wav).stem + ".mp3")
        if p.exists():
            import shutil
            shutil.copy(p, raw)
            return raw
    import edge_tts
    proxy = os.environ.get("HTTPS_PROXY") or None
    comm = edge_tts.Communicate(text, cfg["voice"], rate=cfg.get("rate", "+0%"), pitch=cfg.get("pitch", "+0Hz"), proxy=proxy)
    asyncio.run(comm.save(raw))
    return raw


def synth_line(text, out_wav, preset, backend="piper"):
    """Tạo 1 câu: TTS -> hạ tông (nếu có) -> hiệu ứng -> chuẩn hóa 44.1kHz mono."""
    text = normalize(text)
    if backend == "edge":
        raw = _edge(text, out_wav, preset["edge"])
        filters = []
    else:
        cfg = preset["piper"]
        raw = _piper(text, out_wav, cfg)
        st = cfg.get("pitch_semitones", 0)
        filters = [f"rubberband=pitch={2 ** (st / 12):.4f}:formant=preserved"] if st else []
    if preset.get("fx"):
        filters.append(preset["fx"])
    filters.append("highpass=f=70")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-ac", "1", "-ar", str(SR)]
    if filters:
        cmd += ["-af", ",".join(filters)]
    subprocess.run(cmd + [str(out_wav)], check=True)
    os.remove(raw)
    with wave.open(str(out_wav)) as wf:
        return wf.getnframes() / wf.getframerate()


def edge_whole(lines, preset, out_mp3):
    """Đọc nhiều câu liền một mạch bằng 1 lần gọi Edge. Trả về (file mp3, [(giây bắt đầu, độ dài, từ)])."""
    import edge_tts
    cfg = preset["edge"]
    text = " ".join(normalize(t) for t in lines)
    kw = dict(rate=cfg.get("rate", "+0%"), pitch=cfg.get("pitch", "+0Hz"), proxy=os.environ.get("HTTPS_PROXY") or None)
    try:
        comm = edge_tts.Communicate(text, cfg["voice"], boundary="WordBoundary", **kw)
    except TypeError:
        comm = edge_tts.Communicate(text, cfg["voice"], **kw)
    words = []

    async def run():
        with open(out_mp3, "wb") as f:
            async for ch in comm.stream():
                if ch["type"] == "audio":
                    f.write(ch["data"])
                elif ch["type"] == "WordBoundary":
                    words.append((ch["offset"] / 1e7, ch["duration"] / 1e7, ch["text"]))
    asyncio.run(run())
    if not words:
        raise RuntimeError("không nhận được mốc thời gian từ")
    return out_mp3, words
