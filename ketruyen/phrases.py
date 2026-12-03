"""Chia câu thành từng cụm ý để đọc có ngắt nghỉ như người kể chuyện, không đọc một hơi."""
import re

# khoảng nghỉ (giây) sau mỗi loại dấu
PAUSE = {",": 0.32, ";": 0.45, ":": 0.45, "…": 0.85, ".": 0.6, "?": 0.7, "!": 0.6}


def split_phrases(line, min_words=3):
    text = line.replace("...", "…")
    parts = re.findall(r"[^,;:…\.\?!]+[,;:…\.\?!]*", text)
    out = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        # cụm quá ngắn (vd. "Năm 2021,") thì gộp với cụm sau cho tự nhiên
        if out and len(out[-1].split()) < min_words and out[-1][-1] == ",":
            out[-1] = out[-1] + " " + p
        else:
            out.append(p)
    res = []
    for p in out:
        end = p[-1] if p[-1] in PAUSE else "."
        res.append((p, PAUSE[end]))
    return res
