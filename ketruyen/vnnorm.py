"""Chuyển số thành chữ tiếng Việt để giọng đọc không đọc sai (vd. 1959 -> một nghìn chín trăm năm mươi chín)."""
import re

DIG = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def _three(n, full):
    h, t, u = n // 100, (n // 10) % 10, n % 10
    out = []
    if full or h:
        out += [DIG[h], "trăm"]
    if t == 0:
        if u and (full or h):
            out.append("linh")
    elif t == 1:
        out.append("mười")
    else:
        out += [DIG[t], "mươi"]
    if u:
        if u == 1 and t > 1:
            out.append("mốt")
        elif u == 5 and t > 0:
            out.append("lăm")
        elif u == 4 and t > 1:
            out.append("tư")
        else:
            out.append(DIG[u])
    return out


def num2words(n: int) -> str:
    if n == 0:
        return "không"
    units = ["", "nghìn", "triệu", "tỷ"]
    groups = []
    while n:
        groups.append(n % 1000)
        n //= 1000
    words = []
    for i in range(len(groups) - 1, -1, -1):
        g = groups[i]
        if g == 0:
            continue
        words += _three(g, full=(i != len(groups) - 1))
        if units[i]:
            words.append(units[i])
    return " ".join(words)


def normalize(text: str) -> str:
    text = re.sub(r"(?<=[^\W\d_])(?=\d)|(?<=\d)(?=[^\W\d_])", " ", text)
    text = re.sub(r"(\d+)%", lambda m: num2words(int(m.group(1))) + " phần trăm", text)
    text = re.sub(r"(\d+)[.,](\d+)", lambda m: num2words(int(m.group(1))) + " phẩy " + num2words(int(m.group(2))), text)
    text = re.sub(r"\d+", lambda m: num2words(int(m.group(0))), text)
    return text


if __name__ == "__main__":
    for x in [1919, 1959, 21, 2021, 105, 15, 8700000, 54, 31]:
        print(x, num2words(x))
