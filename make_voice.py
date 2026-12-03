"""Chỉ tạo giọng đọc (giọng nam Edge NamMinh) cho các truyện, lưu ra voice_cache/<id>/sXX_lYY.mp3.
Dùng khi máy dựng video không vào được dịch vụ giọng Edge: chạy file này trên máy có internet,
rồi chép thư mục voice_cache sang máy dựng và đặt KETRUYEN_VOICE_CACHE=voice_cache.

python make_voice.py stories/dyatlov-pass.json stories/molasses-flood.json
"""
import asyncio
import json
import sys
from pathlib import Path

import edge_tts

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ketruyen.presets import PRESETS  # noqa: E402
from ketruyen.vnnorm import normalize  # noqa: E402
from ketruyen.phrases import split_phrases  # noqa: E402


async def main(paths):
    for sp in paths:
        story = json.loads(Path(sp).read_text(encoding="utf-8"))
        cfg = PRESETS[story.get("genre", "history")]["edge"]
        out = Path("voice_cache") / story["id"]
        out.mkdir(parents=True, exist_ok=True)
        for si, sc in enumerate(story["scenes"]):
            for li, text in enumerate(sc["lines"]):
                for pi, (ph, _) in enumerate(split_phrases(text)):
                    f = out / f"s{si:02d}_l{li:02d}_p{pi:02d}.mp3"
                    if f.exists() and f.stat().st_size > 1000:
                        continue
                    await edge_tts.Communicate(normalize(ph), cfg["voice"], rate=cfg["rate"], pitch=cfg["pitch"]).save(str(f))
                    print("ok", f)
    print("XONG")


asyncio.run(main(sys.argv[1:]))
