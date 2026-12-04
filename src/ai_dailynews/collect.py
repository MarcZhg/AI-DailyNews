import json
import calendar
import feedparser
from datetime import datetime, timezone
from ai_dailynews.config import ARCHIVE_FILE, FLUX_RSS, USER_AGENT, RETENTION


def entry_date(entry, now):
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        return datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc)
    return now


def load_archives():
    if not ARCHIVE_FILE.exists():
        return {}
    with open(ARCHIVE_FILE, mode="r", encoding="utf-8") as f:
        return json.load(f)


def collect_and_archive():
    now = datetime.now(timezone.utc)
    cutoff = now - RETENTION
    archives = load_archives()

    added = 0
    for url in FLUX_RSS:
        flux = feedparser.parse(url, agent=USER_AGENT)
        for entry in flux.entries:
            link = entry.get("link", "")
            if not link or link in archives:
                continue
            published = entry_date(entry, now)
            if published < cutoff:
                continue
            archives[link] = {
                "title": entry.get("title", ""),
                "summary": entry.get("summary", ""),
                "link": link,
                "published": published.isoformat()
            }
            added += 1

    before = len(archives)
    archives = {link: a for link, a in archives.items()
                if "published" in a and datetime.fromisoformat(a["published"]) >= cutoff}
    removed = before - len(archives)

    ARCHIVE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(ARCHIVE_FILE, mode="w", encoding="utf-8") as f:
        json.dump(archives, f, indent=4, ensure_ascii=False)

    print(f"Collect: {added} added, {removed} removed, {len(archives)} in archives.")
    return archives


def main():
    collect_and_archive()


if __name__ == "__main__":
    main()
