"""מעדכן את docs/777/draws.json בהגרלות 777 חדשות.

מקור ראשי: myloto.co.il/777 (מתעדכן תוך דקות). גיבוי: lotteryguru.
כלל ברזל: רק מוסיף הגרלות חסרות (תאריך + צהריים/ערב). לעולם לא משנה ולא מוחק רשומה קיימת.
הרצה: python update_777.py
"""
import datetime as dt, html as H, json, os, re, sys
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "docs", "777", "draws.json")
MYLOTO = "https://www.myloto.co.il/777"
GURU = "https://lotteryguru.com/israel-lottery-results/il-777/il-777-results-history"
UA = {"User-Agent": "Mozilla/5.0 (777-site-updater)"}


def now_il():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("Asia/Jerusalem")).replace(tzinfo=None)
    except Exception:
        return dt.datetime.utcnow() + dt.timedelta(hours=2)


def to_text(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h)
    h = re.sub(r"<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", H.unescape(h))


def valid_nums(a):
    return len(a) == 17 and len(set(a)) == 17 and all(1 <= x <= 70 for x in a)


NUM = re.compile(r"(?<![\d/:.,\-])(\d{1,2})(?![\d/:.])")


def from_myloto():
    try:
        r = requests.get(MYLOTO, headers=UA, timeout=40)
        r.raise_for_status()
        t = to_text(r.content.decode("utf-8", "ignore"))
    except Exception as e:
        print("myloto לא זמין:", e)
        return []
    ms = list(re.finditer(r"(\d{5})\D{0,60}?(\d\d)/(\d\d)/(\d{4})\D{0,12}?(\d\d):(\d\d)", t))
    out = []
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else m.end() + 700
        tail = t[m.end():min(end, m.end() + 700)]
        nums = [int(x) for x in NUM.findall(tail)][:17]
        if not valid_nums(nums):
            print("myloto: דילוג על הגרלה", m[1], "- מספרים לא תקינים:", nums)
            continue
        d, mo, y, hh = int(m[2]), int(m[3]), int(m[4]), int(m[5])
        try:
            when = dt.datetime(y, mo, d, hh, int(m[6]))
        except ValueError:
            continue
        out.append((when, sorted(nums), m[1]))
    print("myloto:", ", ".join(f"{o[2]}@{o[0]:%d/%m %H:%M}" for o in out) or "לא נמצאו הגרלות")
    return out


def from_guru():
    try:
        r = requests.get(GURU, params={"r": int(dt.datetime.now().timestamp())}, headers=UA, timeout=40)
        r.raise_for_status()
        t = to_text(r.content.decode("utf-8", "ignore"))
    except Exception as e:
        print("lotteryguru לא זמין:", e)
        return []
    out = []
    pat = re.compile(r"(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4}) (Midday|Evening)")
    ms = list(pat.finditer(t))
    mon = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else m.end() + 400
        nums = [int(x) for x in NUM.findall(t[m.end():min(end, m.end() + 400)])][:17]
        if valid_nums(nums):
            when = dt.datetime(int(m[3]), mon[m[2]], int(m[1]), 13 if m[4] == "Midday" else 20, 0)
            out.append((when, sorted(nums), "guru"))
    print("lotteryguru:", len(out), "הגרלות")
    return out


def main():
    data = json.load(open(FILE, encoding="utf-8"))
    have = {(d[0], d[1]): d for d in data}
    src = from_myloto() or from_guru()
    now, added = now_il(), []
    for when, nums, ref in src:
        if when > now + dt.timedelta(minutes=5):
            continue
        key = (when.strftime("%Y-%m-%d"), "M" if when.hour < 16 else "E")
        if key in have:
            if have[key][2] != nums:
                print("שונה מהקיים (לא נוגע):", key)
            continue
        rec = [key[0], key[1], nums]
        have[key] = rec
        data.append(rec)
        added.append(key)
    if not added:
        print("אין הגרלה חדשה")
        return
    data.sort(key=lambda d: (d[0], 0 if d[1] == "M" else 1))
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print("נוספו:", added)


if __name__ == "__main__":
    main()
