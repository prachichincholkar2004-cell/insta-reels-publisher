import json
import os
import pathlib
import sys
import time
import urllib.parse
import urllib.request

GRAPH_VERSION = os.environ.get("IG_GRAPH_VERSION", "v21.0")
IG_USER_ID = os.environ.get("IG_USER_ID", "").strip()
IG_ACCESS_TOKEN = os.environ.get("IG_ACCESS_TOKEN", "").strip()
EXPECTED_USERNAME = os.environ.get("EXPECTED_USERNAME", "everise.in").strip().lstrip("@").lower()
RELEASE_BASE = os.environ.get(
    "RELEASE_BASE_URL",
    "https://github.com/prachichincholkar2004-cell/insta-reels-publisher/releases/download/v1.0",
).rstrip("/")
LOG_PATH = pathlib.Path("published-log.json")
MANIFEST_PATH = pathlib.Path("reels-manifest.json")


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


def verify_account_guard() -> dict:
    """Abort if the configured ID/token does not belong to the expected Instagram account."""
    if not IG_USER_ID or not IG_ACCESS_TOKEN:
        raise SystemExit("Missing IG_USER_ID or IG_ACCESS_TOKEN environment variables.")
    info = api_get(IG_USER_ID, {"fields": "id,username,name", "access_token": IG_ACCESS_TOKEN})
    actual_username = (info.get("username") or "").strip().lower()
    print(f"Verified target account: id={info.get('id')} username=@{actual_username}")
    if EXPECTED_USERNAME and actual_username != EXPECTED_USERNAME:
        raise SystemExit(
            f"ACCOUNT GUARD BLOCKED: expected @{EXPECTED_USERNAME}, got @{actual_username}. Refusing to post."
        )
    return info


def load_log() -> dict:
    if LOG_PATH.exists():
        return json.loads(LOG_PATH.read_text(encoding="utf-8"))
    return {"published": {}, "queue": []}


def save_log(log: dict) -> None:
    LOG_PATH.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def publish_reel(video_url: str, caption: str, share_to_feed: bool = True) -> dict:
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
    media_id = result["id"]
    meta = api_get(
        media_id,
        {"fields": "id,permalink,media_type,timestamp", "access_token": IG_ACCESS_TOKEN},
    )
    print(f"Published Reel successfully! Media ID: {media_id}")
    print(f"Permalink: {meta.get('permalink', '')}")
    return meta


def main():
    mode = sys.argv[1] if len(sys.argv) >= 2 else "next"
    explicit_url = sys.argv[2] if len(sys.argv) >= 3 else ""

    log = load_log()
    published = log.setdefault("published", {})
    queue = log.setdefault("queue", [])

    if mode == "next":
        remaining = [rid for rid in queue if rid not in published]
        if not remaining:
            print("Queue empty — all reels already published. Nothing to do.")
            return
        reel_id = remaining[0]
        video_url = ""
    else:
        reel_id = mode
        if reel_id in published:
            print(f"Duplicate guard: {reel_id} is already published ({published[reel_id].get('permalink', '')}). Skipping.")
            return
        video_url = explicit_url

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    item = next((x for x in manifest if x["id"] == reel_id), None)
    if not item:
        raise SystemExit(f"Reel ID not found in reels-manifest.json: {reel_id}")

    # Strict account guard before creating any media container
    verify_account_guard()

    if not video_url:
        video_url = item.get("video_url") or f"{RELEASE_BASE}/{reel_id}.mp4"
    full_caption = f"{item['caption']}\n\n{item['hashtags']}"
    meta = publish_reel(video_url, full_caption)

    published[reel_id] = {
        "media_id": str(meta.get("id", "")),
        "permalink": meta.get("permalink", ""),
        "timestamp": meta.get("timestamp", ""),
    }
    log["queue"] = [rid for rid in queue if rid != reel_id]
    save_log(log)
    print(f"Updated {LOG_PATH} — remaining in queue: {len(log['queue'])}")


if __name__ == "__main__":
    main()
