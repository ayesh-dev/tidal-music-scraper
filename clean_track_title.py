import requests
import json
import re
import os
from urllib.parse import quote_plus
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

API_KEY = os.getenv("YOUTUBE_API_KEY_3", "replace with your api key")


def clean_title(title):
    """
    Extract text before any special character such as (, [, {, -, |.
    Example: "Paranoid (In the Style...)" → "Paranoid"
    """
    # Split on first occurrence of special character
    cleaned = re.split(r"[\(\[\{\-\|]", title)[0]
    return cleaned.strip()


def get_youtube_url(query):
    """Search YouTube and return first video URL."""
    if not query.strip():
        return None

    url = (
        f"https://www.googleapis.com/youtube/v3/search"
        f"?part=snippet&type=video&maxResults=1&q={quote_plus(query)}&key={API_KEY}"
    )

    print("\nRequesting:", query)
    response = requests.get(url)
    print("Status Code:", response.status_code)

    if response.status_code != 200:
        return None

    data = response.json()
    if data.get("items"):
        video_id = data["items"][0]["id"]["videoId"]
        return f"https://www.youtube.com/watch?v={video_id}"

    return None


def process_file(input_path, output_path):
    """Adds youtube_url to each track in flat JSON list."""
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for track in data:
        if not isinstance(track, dict):
            continue

        title = (track.get("Title") or "").strip()
        artist = (track.get("Artist") or "").strip()

        if not title:
            continue

        # Clean the title before special characters
        cleaned_title = clean_title(title)

        # Skip if already present
        val = track.get("youtube_url")
        if isinstance(val, str) and val.startswith("http"):
            print(f"Already has URL: {title}, skipping...")
            continue

        # Build search query (title only as requested)
        search_query = cleaned_title

        # Fetch URL
        youtube_url = get_youtube_url(search_query)

        # If not found, insert null
        track["youtube_url"] = youtube_url if youtube_url else None

    # Save output
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print("\n✅ Done → Saved:", output_path)


# ---- RUN ----
process_file("top_200tracks.json", "output.json")
