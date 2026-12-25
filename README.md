# Instagram Reels Auto-Publisher (GitHub Actions + Official Meta Graph API)

Official, safe Instagram Reels publisher using **GitHub Actions** and the **Instagram Graph API** (`v21.0`). No passwords or cookies stored.

## Prerequisites
1. An **Instagram Business Account** linked to a **Facebook Page**.
2. A **Meta Developer App** with `instagram_basic`, `instagram_content_publish`, and `pages_show_list` permissions to generate:
   - `IG_USER_ID` (your Instagram Business Account numeric ID)
   - `IG_ACCESS_TOKEN` (a long-lived Page/User access token)

## Setup
1. Push this folder to a new GitHub repo.
2. In GitHub → **Settings → Secrets and variables → Actions**, add:
   - `IG_USER_ID`
   - `IG_ACCESS_TOKEN`
3. Upload the MP4 files from `reel-studio-kit/out/` as assets in a **public GitHub Release** (so each MP4 has a direct public `https://` download URL).
4. In GitHub → **Actions → Publish Instagram Reel → Run workflow**:
   - Select `reel_id` (e.g. `hi-01-emergency-phone`)
   - Paste the public MP4 release URL into `video_url`
   - Click **Run workflow**
