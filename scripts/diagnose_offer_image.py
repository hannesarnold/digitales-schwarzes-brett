from html.parser import HTMLParser
from urllib.request import Request, urlopen

URL = "https://appack.de/rest-api/drender/63a1a079e4b044b560631974"

class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.text = []
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"): self.skip += 1
    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"): self.skip = max(0, self.skip - 1)
    def handle_data(self, data):
        if not self.skip and data.strip(): self.text.append(data.strip())

req = Request(URL, headers={"User-Agent":"Mozilla/5.0"})
with urlopen(req, timeout=30) as resp:
    html = resp.read().decode("utf-8", "replace")
    print("HTTP:", resp.status)
    print("Content-Type:", resp.headers.get("Content-Type"))
    print("HTML bytes:", len(html.encode("utf-8")))
    parser = VisibleText()
    parser.feed(html)
    print("Visible HTML text (first 2000 chars):", " | ".join(parser.text)[:2000])
    for term in ("entryTitle","entryDescription","worksheetSammlung","63a1a106e4b044b560631975"):
        print("Page contains marker",term,":",term in html)
