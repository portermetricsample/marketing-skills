"""Join saved Google Ads preview evidence locally without modifying either export."""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit


def key(row):
    if not isinstance(row, dict):
        return None
    account, creative = row.get("advertiserId"), row.get("creativeId")
    if (isinstance(account, str) and re.fullmatch(r"AR[0-9]+", account)
            and isinstance(creative, str) and re.fullmatch(r"CR[0-9]+", creative)):
        return account, creative


def safe_url(value, video=False):
    if not isinstance(value, str) or re.search(r"[\s\x00-\x1f\\]", value):
        return False
    try:
        url = urlsplit(value)
        if not url.hostname or url.username is not None or url.scheme not in ("http", "https"):
            return False
        if video:
            return bool(re.fullmatch(r"https://(?:www\.)?youtube\.com/watch\?v=[\w-]{11}", value, re.ASCII))
        return True
    except ValueError:
        return False


def join(report, previews):
    ads = report.get("ads") if isinstance(report, dict) else None
    if not isinstance(ads, list) or not isinstance(previews, list):
        raise ValueError("Expected a report with an ads array and a JSON array of preview rows")
    index = {}
    for row in previews:
        pair = key(row)
        if not pair:
            continue
        pages, videos = index.setdefault(pair, (set(), set()))
        page, video = row.get("landingPageUrl"), row.get("youtubeVideoUrl")
        if row.get("landingPageSource") == "creative_preview" and safe_url(page):
            pages.add(page)
        if safe_url(video, video=True):
            videos.add(video)

    results = []
    for ad in ads:
        pair = key(ad)
        pages, videos = index.get(pair, (set(), set()))
        results.append({
            "advertiserId": pair[0] if pair else None,
            "creativeId": pair[1] if pair else None,
            "status": "invalid_id" if not pair else "matched" if pair in index else "unmatched",
            "previewUrls": sorted(pages),
            "youtubeUrls": sorted(videos),
        })
    return results


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python3 preview_links.py REPORT.json PREVIEWS.json")
    report, previews = (json.loads(Path(p).read_text(encoding="utf-8")) for p in sys.argv[1:])
    print(json.dumps(join(report, previews), indent=2))
