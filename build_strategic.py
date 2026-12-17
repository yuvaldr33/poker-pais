"""בונה את האתר "צ'אנס אסטרטגי" ל-docs/chance/ (GitHub Pages).

רשימת ההגרלות הקבועה: strategic/draws.json (מהחדשה לישנה).
היא מתעדכנת משני מקורות:
  1. המשימה המתוזמנת של Claude, שמוסיפה כל הגרלה חדשה כמה דקות אחרי שהיא נערכת.
  2. myloto.co.il (מתעדכן כמה דקות אחרי ההגרלה; מציג את ההגרלה האחרונה ואת זו שלפניה).
  3. הארכיון הציבורי github.com/laly100/chance-feed (גיבוי, מתעדכן באיחור).
האתר עצמו בודק כל דקה אם יש draws.json חדש ומעדכן את הניתוח בלי רענון.
הרצה ידנית: python build_strategic.py
"""
import csv, datetime as dt, io, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "strategic")
OUT = os.path.join(HERE, "docs", "chance")
CANON = os.path.join(SRC, "draws.json")
FEED = "https://raw.githubusercontent.com/laly100/chance-feed/main/chance.csv"
KEEP = 2000
VALUES = {"7", "8", "9", "10", "J", "Q", "K", "A"}
SCHEDULE = {d: ["09:00", "11:00", "13:00", "15:00", "17:00", "19:00", "21:00"] for d in range(5)}  # 0=ראשון
SCHEDULE[5] = ["10:00", "12:00", "14:00"]
SCHEDULE[6] = ["21:30", "23:30"]


def valid(r):
    return all(r.get(k) in VALUES for k in "SHDC") and isinstance(r.get("n"), int)


MYLOTO = "https://www.myloto.co.il/%D7%A6%D7%90%D7%A0%D7%A1"
SUITW = {"פיק": "S", "עלה": "S", "לב": "H", "יהלום": "D", "תלתן": "C"}


def from_myloto():
    """ההגרלה האחרונה (ואת זו שלפניה) מעמוד הצ'אנס של myloto, רק אם robots.txt מתיר."""
    try:
        import re, requests, urllib.robotparser
        rp = urllib.robotparser.RobotFileParser()
        rr = requests.get("https://www.myloto.co.il/robots.txt", timeout=20)
        rp.parse(rr.text.splitlines() if rr.status_code == 200 else [])
        if not rp.can_fetch("*", MYLOTO):
            print("myloto: robots.txt לא מתיר, מדלג")
            return []
        h = requests.get(MYLOTO, timeout=30, headers={"User-Agent": "chance-site-updater"}).content.decode("utf-8", "ignore")
    except Exception as e:
        print("myloto לא זמין:", e)
        return []
    rows = {}
    for m in re.finditer(r"תוצאות הגרלה:\s*(\d+)</div>\s*<div>מתאריך\s*(\d\d)/(\d\d)/(\d{4})\s*\|\s*(\d\d:\d\d)</div>(.{0,900}?)</div></div>", h, re.S):
        n, d, mo, y, t, body = int(m[1]), m[2], m[3], m[4], m[5], m[6]
        r = dict(n=n, date=f"{y}-{mo}-{d}", time=t)
        for name, v in re.findall(r"<span class='cardname'>([^:<]+):</span>\s*([0-9JQKA]+)", body):
            if name.strip() in SUITW:
                r[SUITW[name.strip()]] = v.strip()
        if valid(r):
            rows[n] = r
    if not rows:  # the page's markup changed (17/12/2026): read the plain text instead
        txt = re.sub(r"<[^>]+>", " ", h)
        txt = re.sub(r"&nbsp;|&#160;", " ", txt)
        txt = re.sub(r"\s+", " ", txt)
        for m in re.finditer(r"תוצאות הגרלה:\s*(\d+)\s*מתאריך\s*(\d\d)/(\d\d)/(\d{4})\s*\|\s*(\d\d:\d\d)(.{0,1500}?)(?=תוצאות הגרלה:\s*\d|$)", txt, re.S):
            n, d, mo, y, t, body = int(m[1]), m[2], m[3], m[4], m[5], m[6]
            r = dict(n=n, date=f"{y}-{mo}-{d}", time=t)
            for name, v in re.findall(r"(פיק|עלה|לב|יהלום|תלתן)\s*:\s*(10|[7-9JQKA])(?![0-9])", body):
                if SUITW[name] not in r:
                    r[SUITW[name]] = v
            if valid(r) and n not in rows:
                rows[n] = r
    if not rows:
        print("myloto: לא זוהו תוצאות; 'תוצאות הגרלה' בעמוד:", "תוצאות הגרלה" in h, "אורך:", len(h))
    out = sorted(rows.values(), key=lambda r: -r["n"])
    print("myloto:", ", ".join(str(r["n"]) for r in out) or "לא נמצאו תוצאות")
    return out


def slot_time(day, t):
    """myloto shows the time it posted the result (11:01, 09:10); the draw's time is the scheduled slot just before it."""
    try:
        slots = SCHEDULE[(dt.date.fromisoformat(day).weekday() + 1) % 7]
        before = [x for x in slots if x <= t]
        return before[-1] if before and t < (before[-1][:2] + ":59") else t
    except Exception:
        return t


def from_feed():
    try:
        import requests
        r = requests.get(FEED, timeout=60)
        r.raise_for_status()
    except Exception as e:
        print("הארכיון לא זמין:", e)
        return []
    rows = []
    for x in csv.reader(io.StringIO(r.content.decode("utf-8-sig"))):
        if len(x) < 6 or not x[1].strip().isdigit():
            continue
        d = dt.datetime.strptime(x[0].strip(), "%d/%m/%Y").date()
        c, di, h, s = (v.strip() for v in x[2:6])
        rows.append(dict(n=int(x[1]), date=d.isoformat(), time="", S=s, H=h, D=di, C=c))
    rows = [r for r in rows if valid(r)]
    rows.sort(key=lambda r: -r["n"])
    rows = rows[:KEEP + 20]
    by_day = {}
    for r in rows:
        by_day.setdefault(r["date"], []).append(r)
    for day, lst in by_day.items():
        lst.sort(key=lambda r: r["n"])
        slots = SCHEDULE[(dt.date.fromisoformat(day).weekday() + 1) % 7]
        if len(lst) == len(slots) or day == rows[0]["date"]:
            for r, t in zip(lst, slots):
                r["time"] = t
    return rows


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    canon = json.load(open(CANON, encoding="utf-8")) if os.path.exists(CANON) else []
    by_n = {r["n"]: r for r in canon if valid(r)}
    # myloto is fast but has been wrong (54045: Q instead of K in hearts), so its rows stay provisional (src "y"):
    # every run takes myloto's latest values again, and the archive – built from the official results – always wins.
    for r in from_myloto():
        cur = by_n.get(r["n"])
        if cur is None or cur.get("src") in ("m", "y"):      # תיקון ידני (src "fix") רק הארכיון מחליף
            r["src"] = "y"
            r["time"] = slot_time(r["date"], r.get("time", ""))
            if cur and cur.get("time") and not r.get("time"):
                r["time"] = cur["time"]
            if cur and any(cur.get(k) != r.get(k) for k in "SHDC"):
                print(f"myloto: הגרלה {r['n']} השתנתה", {k: cur.get(k) for k in "SHDC"}, "->", {k: r[k] for k in "SHDC"})
            by_n[r["n"]] = r
    for r in from_feed():                       # הארכיון הוא הקובע: מחליף כל תוצאה שונה ומאשר תוצאות זמניות
        cur = by_n.get(r["n"])
        if cur is None:
            by_n[r["n"]] = r
            continue
        if any(cur.get(k) != r[k] for k in "SHDC"):
            print(f"תיקון לפי הארכיון: הגרלה {r['n']}", {k: cur.get(k) for k in "SHDC"}, "->", {k: r[k] for k in "SHDC"})
            for k in "SHDC":
                cur[k] = r[k]
        cur.pop("src", None)
        if not cur.get("time") and r["time"]:
            cur["time"] = r["time"]
    rows = sorted(by_n.values(), key=lambda r: -r["n"])
    # רק רצף בלי חורים מהחדשה אחורה
    clean = [rows[0]]
    for r in rows[1:]:
        if r["n"] != clean[-1]["n"] - 1:
            break
        clean.append(r)
    rows = clean[:KEEP]
    data = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    json.dump(rows, open(CANON, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    os.makedirs(OUT, exist_ok=True)
    tpl = open(os.path.join(SRC, "template.html"), encoding="utf-8").read()
    head = open(os.path.join(SRC, "head.html"), encoding="utf-8").read()
    import hashlib
    build = hashlib.sha1((head + tpl).encode("utf-8")).hexdigest()[:10]   # משתנה רק כשהעיצוב/הקוד משתנה
    html = head + tpl.replace("__DATA__", data).replace("__BUILD__", build) + "\n</body>\n</html>\n"
    open(os.path.join(OUT, "version.json"), "w", encoding="utf-8").write(json.dumps({"build": build}))
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(html)
    open(os.path.join(OUT, "draws.json"), "w", encoding="utf-8").write(data)
    hist = os.path.join(SRC, "history.txt")
    if os.path.exists(hist):
        open(os.path.join(OUT, "history.txt"), "w", encoding="utf-8").write(open(hist, encoding="utf-8").read())
    for f in ("manifest.webmanifest", "icon.svg", "hdates.txt", "sw.js"):
        if not os.path.exists(os.path.join(SRC, f)):
            continue
        open(os.path.join(OUT, f), "w", encoding="utf-8").write(open(os.path.join(SRC, f), encoding="utf-8").read())
    upd = os.path.join(SRC, "upd")
    if os.path.isdir(upd):
        os.makedirs(os.path.join(OUT, "upd"), exist_ok=True)
        for f in os.listdir(upd):
            open(os.path.join(OUT, "upd", f), "wb").write(open(os.path.join(upd, f), "rb").read())
    print(f"צ'אנס אסטרטגי: הגרלה אחרונה {rows[0]['n']} ({rows[0]['date']} {rows[0]['time']}), {len(rows)} הגרלות")


if __name__ == "__main__":
    main()
