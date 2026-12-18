from __future__ import annotations

import json
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

URL = "https://appack.de/rest-api/drender/63a1a079e4b044b560631974"
WORKSHEET_URL = "https://appack.de/rest-api/public/workbook/worksheet/63a1a106e4b044b560631988"
COLLECTION_URL = "https://appack.de/rest-api/public/workbook/worksheet/63a1a106e4b044b560631975"


def safe_url(url):
    try:
        p = urlsplit(url)
        return f"{p.scheme}://{p.netloc}{p.path}"
    except Exception:
        return "(unlesbar)"


def main():
    report = {
        "page_url": URL,
        "title": "",
        "body_text": "",
        "images": [],
        "links": [],
        "json_candidates": [],
        "responses": [],
        "worksheet_raw": "",
        "html_snippets": [],
        "scripts": [],
        "collection_test": {},
        "workbook_js_snippets": [],
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(
            viewport={"width": 1400, "height": 2200},
            locale="de-DE",
        )

        def on_response(response):
            try:
                host = (urlsplit(response.url).hostname or "").lower()
            except Exception:
                host = ""

            if not (
                host == "appack.de"
                or host.endswith(".appack.de")
            ):
                return

            entry = {
                "url": safe_url(response.url),
                "status": response.status,
                "content_type": response.headers.get("content-type", ""),
            }

            if "/rest-api/public/workbook/worksheet/" in response.url:
                try:
                    entry["method"] = response.request.method
                    post_data = response.request.post_data or ""
                    entry["post_data"] = post_data[:5000]
                except Exception:
                    pass

            report["responses"].append(entry)

            if "/rest-api/public/workbook/worksheet/" in response.url:
                try:
                    raw = response.body().decode("utf-8", errors="replace")
                    report["worksheet_raw"] = raw[:30000]
                except Exception:
                    pass

            try:
                payload = response.json()
            except Exception:
                return

            def walk(value, path="$"):
                if isinstance(value, dict):
                    keys = list(value.keys())
                    interesting = {}
                    for key, child in value.items():
                        k = key.lower()
                        if any(term in k for term in (
                            "title", "name", "text", "html",
                            "image", "img", "media", "url",
                            "date", "created", "updated"
                        )):
                            if isinstance(child, (str, int, float, bool)) or child is None:
                                text = "" if child is None else str(child).strip()
                                if len(text) > 400:
                                    text = text[:400] + "…"
                                interesting[key] = text
                    if interesting:
                        report["json_candidates"].append({
                            "path": path,
                            "fields": interesting,
                            "keys": keys[:40],
                        })
                    for key, child in value.items():
                        walk(child, f"{path}.{key}")
                elif isinstance(value, list):
                    for i, child in enumerate(value[:100]):
                        walk(child, f"{path}[{i}]")

            walk(payload)

        page.on("response", on_response)

        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(12000)

        # Den öffentlichen Worksheet-Endpunkt mit derselben
        # Browser-Sitzung direkt abrufen.
        try:
            ws = page.request.post(
                WORKSHEET_URL,
                data={},
                timeout=30000,
            )
            report["worksheet_status"] = ws.status
            report["worksheet_raw"] = ws.text()[:30000]
        except Exception as exc:
            report["worksheet_error"] = str(exc)[:500]

        report["title"] = page.title()

        # Eigentlichen Beitrags-Datenspeicher direkt im Seitenkontext testen.
        try:
            report["collection_test"] = page.evaluate(
                """async (url) => {
                    const variants = [
                        {},
                        {
                            filter: {},
                            offset: 0,
                            limit: 20,
                            sort: "_autoId",
                            direction: "desc"
                        }
                    ];
                    const out = [];
                    for (const body of variants) {
                        const r = await fetch(url, {
                            method: "POST",
                            headers: {"Content-Type": "application/json"},
                            body: JSON.stringify(body)
                        });
                        out.push({
                            status: r.status,
                            text: (await r.text()).slice(0, 30000)
                        });
                    }
                    return {variants: out};
                }""",
                COLLECTION_URL,
            )
        except Exception as exc:
            report["collection_test"] = {
                "error": str(exc)[:500]
            }

        # Workbook-JavaScript untersuchen: so sehen wir, ob Appack
        # spezielle Header oder ein besonderes Antwortformat nutzt.
        try:
            js_response = page.request.get(
                "https://cdn.appack.de/modules/appack.workbook-1.4.1.js",
                timeout=30000,
            )
            js_text = js_response.text()
            js_lower = js_text.lower()
            js_snippets = []
            for needle in (
                "worksheet/",
                "function load",
                "load:",
                "workbook.load",
                "fetch(",
                "$.ajax",
            ):
                pos = js_lower.find(needle.lower())
                if pos >= 0:
                    js_snippets.append(
                        js_text[max(0, pos - 1800): min(len(js_text), pos + 5000)]
                    )
            report["workbook_js_snippets"] = js_snippets[:12]
        except Exception:
            pass

        try:
            html = page.content()
            needles = [
                "worksheet",
                "workbook",
                "63a1a106",
                "Angebote",
                "angebot",
                "row",
                "record",
            ]
            snippets = []
            lower = html.lower()
            for needle in needles:
                start = 0
                needle_lower = needle.lower()
                while True:
                    pos = lower.find(needle_lower, start)
                    if pos < 0:
                        break
                    snippets.append(
                        html[max(0, pos - 900): min(len(html), pos + 1800)]
                    )
                    start = pos + len(needle_lower)
                    if len(snippets) >= 30:
                        break
                if len(snippets) >= 30:
                    break
            report["html_snippets"] = snippets[:30]
        except Exception:
            pass

        try:
            scripts = page.locator("script").evaluate_all(
                """els => els.map(el => ({
                    src: el.src || "",
                    text: (el.textContent || "").trim().slice(0, 8000)
                }))"""
            )
            report["scripts"] = scripts[:60]
        except Exception:
            pass

        try:
            body = page.locator("body").inner_text(timeout=5000)
            report["body_text"] = body[:12000]
        except Exception:
            pass

        try:
            images = page.locator("img").evaluate_all(
                """els => els.map(el => ({
                    src: el.currentSrc || el.src || "",
                    alt: el.alt || "",
                    width: el.naturalWidth || 0,
                    height: el.naturalHeight || 0
                }))"""
            )
            clean = []
            seen = set()
            for item in images:
                src = item.get("src", "")
                if not src or src in seen:
                    continue
                seen.add(src)
                clean.append({
                    "src": src,
                    "alt": item.get("alt", ""),
                    "width": item.get("width", 0),
                    "height": item.get("height", 0),
                })
            report["images"] = clean[:80]
        except Exception:
            pass

        try:
            links = page.locator("a").evaluate_all(
                """els => els.map(el => ({
                    href: el.href || "",
                    text: (el.innerText || "").trim()
                }))"""
            )
            clean = []
            seen = set()
            for item in links:
                href = item.get("href", "")
                key = (href, item.get("text", ""))
                if not href or key in seen:
                    continue
                seen.add(key)
                clean.append(item)
            report["links"] = clean[:80]
        except Exception:
            pass

        browser.close()

    # doppelte JSON-Kandidaten reduzieren
    unique = []
    seen = set()
    for item in report["json_candidates"]:
        key = json.dumps(item["fields"], sort_keys=True, ensure_ascii=False)
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    report["json_candidates"] = unique[:80]

    # Antwortliste deduplizieren
    unique_responses = []
    seen_resp = set()
    for item in report["responses"]:
        key = (item["url"], item["status"], item["content_type"])
        if key in seen_resp:
            continue
        seen_resp.add(key)
        unique_responses.append(item)
    report["responses"] = unique_responses[:80]

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
