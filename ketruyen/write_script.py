"""Tự động viết kịch bản: lấy bài Wikipedia tiếng Anh -> Claude viết lại thành kịch bản tiếng Việt (JSON).
Cần biến môi trường ANTHROPIC_API_KEY.

python -m ketruyen.write_script "Dancing plague of 1518" --genre mystery
python -m ketruyen.write_script --next      (lấy chủ đề tiếp theo chưa làm trong ideas.txt)
python -m ketruyen.write_script --url https://... --genre horror   (đọc bài từ web nước ngoài)
"""
import argparse
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

from .art import MOTIFS

ROOT = Path(__file__).resolve().parent.parent
MODEL = os.environ.get("KETRUYEN_MODEL", "claude-sonnet-5-5")

PROMPT = """Bạn là biên kịch cho kênh kể chuyện có thật bằng tiếng Việt (YouTube, TikTok, Facebook).
Dựa trên tư liệu tiếng Anh bên dưới, hãy viết một kịch bản đọc khoảng 2 phút (350–420 chữ tiếng Việt).

Yêu cầu:
- Viết lại hoàn toàn bằng lời của bạn, KHÔNG dịch nguyên văn câu nào từ nguồn.
- Chỉ dùng sự kiện có trong tư liệu; chỗ nào chưa chắc chắn thì nói "theo một số ghi chép". Không bịa chi tiết.
- Mở đầu bằng 1 câu "móc" gây tò mò trong 3 giây đầu. Kết bằng 1 câu hỏi khán giả + mời theo dõi kênh.
- Tôn trọng nạn nhân, không miêu tả máu me chi tiết.
- Câu ngắn, dễ đọc thành tiếng. Số có thể viết bằng chữ số, hệ thống tự đọc thành chữ.
- Chia 6–8 cảnh, mỗi cảnh 2–4 câu. Mỗi cảnh chọn 1 "motif" hình minh họa trong danh sách: {motifs}
- genre là một trong: history, horror, mystery.

Chỉ trả về JSON hợp lệ dạng:
{{"id": "slug-khong-dau", "title": "...", "subtitle": "Địa điểm, năm", "genre": "{genre}",
  "scenes": [{{"motif": "...", "lines": ["...", "..."]}}]}}

TƯ LIỆU ({title}):
{text}
"""


def wiki_text(title, lang="en"):
    q = urllib.parse.urlencode({"action": "query", "prop": "extracts", "explaintext": 1, "titles": title,
                                "format": "json", "redirects": 1})
    req = urllib.request.Request(f"https://{lang}.wikipedia.org/w/api.php?{q}", headers={"User-Agent": "ketruyen-bot/1.0"})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    page = next(iter(data["query"]["pages"].values()))
    return page["title"], page.get("extract", "")[:30000]


def url_text(url):
    """Đọc bài báo/trang web nước ngoài bất kỳ bằng newspaper4k (repo bạn đã fork)."""
    from newspaper import Article
    a = Article(url)
    a.download()
    a.parse()
    return a.title, a.text[:30000]


def write(title, genre="history", url=None):
    import anthropic
    real_title, text = url_text(url) if url else wiki_text(title)
    msg = anthropic.Anthropic().messages.create(
        model=MODEL, max_tokens=4000,
        messages=[{"role": "user", "content": PROMPT.format(motifs=", ".join(MOTIFS), genre=genre, title=real_title, text=text)}])
    raw = msg.content[0].text
    story = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
    story["genre"] = story.get("genre", genre)
    story["sources"] = [{"name": real_title, "url": url} if url else
                        {"name": f"Wikipedia: {real_title}",
                         "url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(real_title.replace(" ", "_"))}]
    for sc in story["scenes"]:
        if sc.get("motif") not in MOTIFS:
            sc["motif"] = "mountain_night" if story["genre"] != "history" else "harbor_city"
    out = ROOT / "stories" / f"{story['id']}.json"
    out.write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def next_idea():
    done = (ROOT / "stories" / "done.txt")
    used = set(done.read_text(encoding="utf-8").splitlines()) if done.exists() else set()
    for line in (ROOT / "ideas.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        genre, title = [x.strip() for x in line.split("|", 1)]
        if title not in used:
            with open(done, "a", encoding="utf-8") as f:
                f.write(title + "\n")
            return title, genre
    return None, None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("title", nargs="?")
    ap.add_argument("--genre", default="history")
    ap.add_argument("--next", action="store_true")
    ap.add_argument("--url", help="link bài viết nước ngoài (thay cho Wikipedia)")
    a = ap.parse_args()
    title, genre = next_idea() if a.next else (a.title, a.genre)
    if not title and not a.url:
        raise SystemExit("Hết chủ đề trong ideas.txt")
    print(write(title, genre, a.url))
