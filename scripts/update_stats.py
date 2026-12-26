import os, json, re, html, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
OUT_PATH = os.path.join(os.path.dirname(__file__), "..", "stats", "live_stats.json")

CHANNELS = [
    ("@justagewell", "UC6xKPvjR7-uIy9ytn8Doy9g", "은퇴·노후·생활"),
    ("@돈이닿는곳", "UCfAfzPqMG2fpIgaMrquvIRQ", "돈·경제·세테크"),
    ("@세상돌아가는꼴tv", "UChKcIZCzFQ1b30tJJ-POH0g", "이슈·사건·실화"),
]

TISTORY_RSS = [
    (1, "https://namikko-note.tistory.com/rss"),
    (2, "https://namikko-ai.tistory.com/rss"),
    (3, "https://namikko-save.tistory.com/rss"),
    (4, "https://namikko-senior.tistory.com/rss"),
    (5, "https://namikko-car.tistory.com/rss"),
]

def api_get(path, params):
    p = dict(params)
    p["key"] = KEY
    url = f"https://www.googleapis.com/youtube/v3/{path}?" + urllib.parse.urlencode(p)
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))

def parse_iso_dur(s):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)

def fetch_rss_items(url, limit=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read()
    root = ET.fromstring(data)
    items = []
    for it in root.findall(".//item")[:limit]:
        title = html.unescape((it.findtext("title") or "").strip())
        link = (it.findtext("link") or "").strip()
        pub = (it.findtext("pubDate") or "").strip()
        if title and link:
            items.append({"title": title, "url": link, "pub_date": pub})
    return items

def main():
    with open(OUT_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 1. YouTube Data API v3 (only overwrite when API succeeds!)
    if KEY:
        new_channels = []
        for handle, cid, desc in CHANNELS:
            ch_res = api_get("channels", {"part": "snippet,statistics,contentDetails", "id": cid})
            item = ch_res["items"][0]
            stats = item.get("statistics", {})
            subs = None if stats.get("hiddenSubscriberCount") else int(stats.get("subscriberCount", 0))
            uploads_pl = item["contentDetails"]["relatedPlaylists"]["uploads"]
            pl_res = api_get("playlistItems", {"part": "contentDetails", "playlistId": uploads_pl, "maxResults": 50})
            vids = [it["contentDetails"]["videoId"] for it in pl_res.get("items", [])]
            videos = []
            if vids:
                v_res = api_get("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(vids[:50])})
                for vi in v_res.get("items", []):
                    vs = vi.get("statistics", {})
                    dur_s = parse_iso_dur(vi["contentDetails"].get("duration"))
                    videos.append({
                        "video_id": vi["id"],
                        "title": vi["snippet"]["title"],
                        "views": int(vs.get("viewCount", 0)),
                        "likes": int(vs.get("likeCount", 0)),
                        "comments": int(vs.get("commentCount", 0)),
                        "duration_sec": dur_s,
                        "published_at": vi["snippet"].get("publishedAt", ""),
                        "format": "shorts" if dur_s <= 180 else "longform",
                        "status": "ok",
                        "note": "",
                    })
                videos.sort(key=lambda x: x["views"], reverse=True)
            new_channels.append({
                "handle": handle,
                "channel_id": cid,
                "label": desc,
                "subscribers": subs,
                "total_views": int(stats.get("viewCount", 0)),
                "video_count": len(videos),
                "videos": videos,
            })
        data["channels"] = new_channels
        data["source"] = "youtube_data_api_v3"

    # 2. Naver Blog RSS (preserve previous posts if fetch fails)
    try:
        np = fetch_rss_items("https://rss.blog.naver.com/3yearsold_cafe.xml", limit=10)
        if np:
            data.setdefault("naver_blog", {})["posts"] = np[:5]
    except Exception as e:
        print("WARN naver rss:", e)

    # 3. Tistory 1~5 RSS
    by_num = {s.get("shop_number"): s for s in data.get("tistory_shops", [])}
    for num, url in TISTORY_RSS:
        if num not in by_num:
            continue
        try:
            tp = fetch_rss_items(url, limit=20)
            by_num[num]["posts"] = tp
            by_num[num]["post_count"] = len(tp)
        except Exception as e:
            print(f"WARN tistory {num} rss:", e)

    data["measured_at"] = datetime.now(KST).isoformat(timespec="seconds")
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("UPDATED:", data["measured_at"])

if __name__ == "__main__":
    main()
