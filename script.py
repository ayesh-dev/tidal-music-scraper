import requests
import json
import os
from urllib.parse import quote_plus
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

API_KEY = os.getenv("YOUTUBE_API_KEY", "replace with your api key")

def get_youtube_url(query):
    """Search YouTube and return first video URL (debug info included)."""
    if not query.strip():
        print("Empty query, skipping...")
        return None

    url = (
        f"https://www.googleapis.com/youtube/v3/search"
        f"?part=snippet&type=video&maxResults=1&q={quote_plus(query)}&key={API_KEY}"
    )

    print("\nRequesting:", query)
    response = requests.get(url)
    print("Status Code:", response.status_code)

    if response.status_code != 200:
        print("Error in API request:", response.text[:200])
        return None

    data = response.json()
    if data.get("items"):
        video_id = data["items"][0]["id"]["videoId"]
        video_url = f"https://www.youtube.com/watch?v={video_id}"
        print("Found URL:", video_url)
        return video_url

    print("No video found for this query.")
    return None

def process_file(input_path, output_path):
    """Process JSON file: add YouTube URLs for tracks."""
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for album in data:
        if not isinstance(album, dict):
            continue
        album_artist = (album.get("Artist") or "").strip()
        album_title = (album.get("Title") or "").strip()
        if not album_artist and not album_title:
            print("Album missing artist and title, skipping...")
            continue

        for track in album.get("Tracks", []):
            if not isinstance(track, dict):
                continue
            track_title = (track.get("Title") or "").strip()
            track_artist = (track.get("Artist") or "").strip()
            if not track_title:
                print("Track title missing, skipping...")
                continue

            val = track.get("youtube_url")
            if isinstance(val, str) and val.startswith("http"):
                print(f"Already has URL for track: {track_title}, skipping...")
                continue

            # Search query: track artist + album title + track title
            search_query = f"{track_artist or album_artist} {album_title} {track_title}"
            track["youtube_url"] = get_youtube_url(search_query)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print("\n✅ Done → Saved:", output_path)


# ---- RUN ----
process_file("top_albums.json", "output.json")
