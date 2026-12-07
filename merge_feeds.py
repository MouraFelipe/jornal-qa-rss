"""Junta varios feeds RSS/Atom em um feed por grupo (definidos em feeds.json).

Gera docs/<grupo>.xml, publicado pelo GitHub Pages.
"""
import calendar
import json
import re
import sys
import time
from email.utils import formatdate
from pathlib import Path
from xml.sax.saxutils import escape

import feedparser

ROOT = Path(__file__).parent
OUT_DIR = ROOT / "docs"
MAX_ITEMS = 50
USER_AGENT = "Mozilla/5.0 (compatible; jornal-qa-rss/1.0; +https://github.com)"


def entry_time(entry):
    for key in ("published_parsed", "updated_parsed"):
        value = entry.get(key)
        if value:
            return calendar.timegm(value)
    return 0


def clean_summary(text, limit=400):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] + ("..." if len(text) > limit else "")


def matches(entry, patterns):
    if not patterns:
        return True
    haystack = f"{entry.get('title', '')} {entry.get('summary', '')}"
    return any(p.search(haystack) for p in patterns)


def collect(cfg):
    patterns = [re.compile(r"\b" + re.escape(k), re.IGNORECASE) for k in cfg.get("keywords", [])]
    items, seen = [], set()

    for url in cfg["feeds"]:
        parsed = feedparser.parse(url, agent=USER_AGENT)
        if parsed.bozo and not parsed.entries:
            print(f"  [AVISO] {url}: {parsed.get('bozo_exception')}", file=sys.stderr)
            continue
        source = parsed.feed.get("title", url)
        count = 0
        for entry in parsed.entries:
            link = entry.get("link")
            if not link or link in seen or not matches(entry, patterns):
                continue
            seen.add(link)
            count += 1
            items.append({
                "title": entry.get("title", "(sem titulo)"),
                "link": link,
                "summary": clean_summary(entry.get("summary", "")),
                "source": source,
                "time": entry_time(entry),
            })
        print(f"  {url}: {count} itens")
    return items


def write_group(name, cfg, items):
    if not items:
        print(f"=> nenhum item em '{name}', mantendo o arquivo anterior")
        return

    items.sort(key=lambda i: i["time"], reverse=True)
    items = items[:cfg.get("max_items", MAX_ITEMS)]
    newest = items[0]["time"] if items and items[0]["time"] else 0

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0"><channel>',
        f"<title>{escape(cfg['title'])}</title>",
        f"<description>{escape(cfg.get('description', ''))}</description>",
        "<link>https://github.com</link>",
    ]
    if newest:
        parts.append(f"<lastBuildDate>{formatdate(newest)}</lastBuildDate>")
    for i in items:
        parts.append("<item>")
        parts.append(f"<title>{escape(i['title'])}</title>")
        parts.append(f"<link>{escape(i['link'])}</link>")
        parts.append(f'<guid isPermaLink="true">{escape(i["link"])}</guid>')
        parts.append(f"<description>{escape('[' + i['source'] + '] ' + i['summary'])}</description>")
        parts.append(f"<category>{escape(i['source'])}</category>")
        if i["time"]:
            parts.append(f"<pubDate>{formatdate(i['time'])}</pubDate>")
        parts.append("</item>")
    parts.append("</channel></rss>")

    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / f"{name}.xml").write_text("\n".join(parts), encoding="utf-8")
    print(f"=> docs/{name}.xml com {len(items)} itens")


def main():
    config = json.loads((ROOT / "feeds.json").read_text(encoding="utf-8"))
    collected = {}
    for name, cfg in config.items():
        if "feeds" in cfg:
            print(f"[{name}]")
            collected[name] = collect(cfg)
            write_group(name, cfg, collected[name])
    # grupos que juntam outros grupos (ex.: "jornal" = qa + comunidade + dev-ti)
    for name, cfg in config.items():
        if "groups" in cfg:
            print(f"[{name}] = {' + '.join(cfg['groups'])}")
            items, seen = [], set()
            for g in cfg["groups"]:
                for i in collected.get(g, []):
                    if i["link"] not in seen:
                        seen.add(i["link"])
                        items.append(i)
            write_group(name, cfg, items)
    (OUT_DIR / ".nojekyll").touch()


if __name__ == "__main__":
    main()
