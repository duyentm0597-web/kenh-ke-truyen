"""Giọng đọc, màu sắc và nhạc nền cho từng thể loại truyện."""

PRESETS = {
    "history": {
        "label": "Lịch sử / tư liệu",
        # piper (offline): giọng nữ VAIS-1000, đọc vừa phải, ấm
        "piper": {"model": "vi_VN-vais1000-medium", "length_scale": 1.3, "pitch_semitones": -1.0},
        # edge-tts (online, giọng nam NamMinh - giọng mặc định của kênh): trầm, kiểu phim tài liệu
        "edge": {"voice": "vi-VN-NamMinhNeural", "rate": "-10%", "pitch": "-5Hz"},
        "fx": "aecho=0.8:0.6:40:0.1,bass=g=3:f=150",
        "pause_scale": 1.0,
        "pause_after_line": 0.6,
        "pause_after_scene": 1.1,
        "music": "pad_warm",
        "music_db": -24,
        "palette": {"sky_top": (48, 38, 30), "sky_bottom": (150, 110, 70), "ink": (25, 18, 14),
                    "accent": (214, 160, 80), "text": (255, 244, 225), "particles": "dust"},
    },
    "horror": {
        "label": "Rùng rợn có thật",
        "piper": {"model": "vi_VN-vais1000-medium", "length_scale": 1.5, "pitch_semitones": -3.0},
        "edge": {"voice": "vi-VN-NamMinhNeural", "rate": "-15%", "pitch": "-8Hz"},
        "fx": "aecho=0.8:0.7:90|160:0.2|0.12,bass=g=4:f=140,lowpass=f=8000",
        "pause_scale": 1.25,
        "pause_after_line": 0.8,
        "pause_after_scene": 1.4,
        "music": "drone_dark",
        "music_db": -22,
        "palette": {"sky_top": (6, 10, 20), "sky_bottom": (40, 55, 80), "ink": (3, 5, 10),
                    "accent": (170, 200, 235), "text": (235, 240, 255), "particles": "snow"},
    },
    "mystery": {
        "label": "Bí ẩn",
        "piper": {"model": "vi_VN-vais1000-medium", "length_scale": 1.4, "pitch_semitones": -2.0},
        "edge": {"voice": "vi-VN-NamMinhNeural", "rate": "-12%", "pitch": "-6Hz"},
        "fx": "aecho=0.8:0.6:70:0.15,bass=g=3:f=150",
        "pause_scale": 1.15,
        "pause_after_line": 0.7,
        "pause_after_scene": 1.2,
        "music": "drone_dark",
        "music_db": -24,
        "palette": {"sky_top": (20, 12, 30), "sky_bottom": (80, 50, 100), "ink": (10, 5, 15),
                    "accent": (200, 160, 230), "text": (245, 235, 255), "particles": "dust"},
    },
}
