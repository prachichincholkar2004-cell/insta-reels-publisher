import json
import os
import sys
import time
import urllib.parse
import urllib.request

GRAPH_VERSION = os.environ.get("IG_GRAPH_VERSION", "v21.0")
IG_USER_ID = os.environ.get("IG_USER_ID", "").strip()
IG_ACCESS_TOKEN = os.environ.get("IG_ACCESS_TOKEN", "").strip()


def api_post(path: str, params: dict) -> dict:
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{path}"
    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def api_get(path: str, params: dict) -> dict:
    qs = urllib.parse.urlencode(params)
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{path}?{qs}"
    with urllib.request.urlopen(url, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def publish_reel(video_url: str, caption: str, share_to_feed: bool = True) -> dict:
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        raise SystemExit("Missing IG_USER_ID or IG_ACCESS_TOKEN environment variables.")

    # 1. Create REELS media container
    print(f"Creating Reel container for: {video_url}")
    container = api_post(
        f"{IG_USER_ID}/media",
        {
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "share_to_feed": "true" if share_to_feed else "false",
            "access_token": IG_ACCESS_TOKEN,
        },
    )
    creation_id = container["id"]
    print(f"Container created: {creation_id}")

    # 2. Poll processing status
    for attempt in range(1, 31):
        status = api_get(
            creation_id,
            {"fields": "status_code,status", "access_token": IG_ACCESS_TOKEN},
        )
        code = status.get("status_code")
        print(f"Poll {attempt}/30: {code} ({status.get('status', '')})")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram container failed: {status}")
        time.sleep(10)
    else:
        raise TimeoutError("Timed out waiting for Instagram to process the Reel.")

    # 3. Publish container
    result = api_post(
        f"{IG_USER_ID}/media_publish",
        {"creation_id": creation_id, "access_token": IG_ACCESS_TOKEN},
    )
    print(f"Published Reel successfully! Media ID: {result.get('id')}")
    return result


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python scripts/publish_ig.py <reel-id> <public-mp4-url>")
    reel_id = sys.argv[1]
    video_url = sys.argv[2]

    with open("reels-manifest.json", encoding="utf-8") as f:
        manifest = json.load(f)
    item = next((x for x in manifest if x["id"] == reel_id), None)
    if not item:
        raise SystemExit(f"Reel ID not found in reels-manifest.json: {reel_id}")

    full_caption = f"{item['caption']}\n\n{item['hashtags']}"
    publish_reel(video_url, full_caption)


if __name__ == "__main__":
    main()
