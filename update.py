"""Reads official pages and updates notifications.json. Uses only the standard library."""
import datetime as dt, json, os, re, sys, urllib.parse, urllib.request
from html.parser import HTMLParser

TNPSC = "https://apply.tnpscexams.in/notification?app_id=UElZMDAwMDAwMQ%3D%3D"
PAGES = {"TN TRB": "https://www.trb.tn.gov.in/", "UPSC": "https://upsc.gov.in/whats-new",
         "RRB Chennai": "https://www.rrbchennai.gov.in/"}
WORDS = re.compile(r"recruitment|notification|vacanc|advertisement|engineer|\bCEN\b|examination", re.I)
KNOWN = {"14/2026"}  # already built into the app
TODAY = dt.date.today()

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.rows, self.href, self.text, self.cell = [], [], None, [], None
    def handle_starttag(self, tag, attrs):
        if tag == "a": self.href, self.text = dict(attrs).get("href"), []
        if tag == "tr": self.rows.append([])
        if tag in ("td", "th"): self.cell = []
    def handle_data(self, data):
        if self.href: self.text.append(data)
        if self.cell is not None: self.cell.append(data)
    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            self.links.append((" ".join("".join(self.text).split()), self.href))
            self.href = None
        if tag in ("td", "th") and self.cell is not None and self.rows:
            self.rows[-1].append(" ".join("".join(self.cell).split()))
            self.cell = None

def read(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    page = Page()
    page.feed(urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "replace"))
    return page

def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default

items = [x for x in load("notifications.json", []) if x["last"] >= TODAY.isoformat()]
seen = load("seen.json", {})
names = {x["name"] for x in items}
ok = 0

def add(item):
    if item["name"] not in names:
        names.add(item["name"])
        items.insert(0, item)

try:
    for row in read(TNPSC).rows:
        if len(row) > 4 and re.fullmatch(r"\d+/\d{4}", row[0]) and row[0] not in KNOWN:
            last = dt.datetime.strptime(row[4], "%d/%m/%Y").date()
            if last >= TODAY:
                add({"name": f"TNPSC {row[2]} ({row[0]})", "qualification": "Check the notification for eligibility",
                     "last": last.isoformat(), "url": "https://www.tnpsc.gov.in"})
        if row and re.fullmatch(r"\d+/\d{4}", row[0]): ok = 1
    print("TNPSC: read" if ok else "TNPSC: no table found, check the page")
except Exception as e:
    print("TNPSC failed:", e)

for source, url in PAGES.items():
    try:
        found = {}
        for text, href in read(url).links:
            link = urllib.parse.quote(urllib.parse.urljoin(url, href), safe=":/?&=%#.-_~")
            if len(text) > 20 and WORDS.search(text) and link.startswith("http"):
                found[text[:150]] = link.replace("http://", "https://", 1)
        if not found:
            print(source + ": no matching links"); continue
        ok += 1
        if source in seen:  # the first run only records what is already there
            for text in [t for t in found if t not in seen[source]][:10]:
                add({"name": f"{source}: {text}", "auto": True, "found": TODAY.isoformat(),
                     "last": (TODAY + dt.timedelta(days=30)).isoformat(),
                     "qualification": "Found automatically. Open the site for details.", "url": found[text]})
        seen[source] = (list(found) + [t for t in seen.get(source, []) if t not in found])[:500]
        print(f"{source}: {len(found)} links")
    except Exception as e:
        print(source, "failed:", e)

json.dump(items[:60], open("notifications.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
json.dump(seen, open("seen.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
if not ok: sys.exit("No source could be read")
