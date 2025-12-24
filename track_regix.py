import requests
import base64
import json
import time
import re
import os
from urllib.parse import quote
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# -------------------- CONFIG --------------------
CLIENT_ID = os.getenv("TIDAL_CLIENT_ID", "replace with your api key")
CLIENT_SECRET = os.getenv("TIDAL_CLIENT_SECRET", "replace with your api key")
SEARCH_QUERY = "top tracks"
COUNTRY_CODE = "US"
OUTPUT_FILE = "top_tracks.json"
LIMIT = 200
PAGE_LIMIT = 50
# Base URL for OpenAPI
BASE_URL = "https://openapi.tidal.com/v2"
# ------------------------------------------------

def generate_token():
    url = "https://auth.tidal.com/v1/oauth2/token"
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    data = {"grant_type": "client_credentials"}
    auth = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
    response = requests.post(url, headers={**headers, "Authorization": f"Basic {auth}"}, data=data)
    response.raise_for_status()
    print("✅ Token generated successfully — script is running…")
    return response.json()["access_token"]

def iso_to_mmss(duration):
    """Convert ISO 8601 duration like PT245S or PT4M5S to MM:SS"""
    if not duration or duration == "N/A":
        return "N/A"
    m = re.match(r"PT(?:(\d+)M)?(?:(\d+)S)?", duration)
    if m:
        minutes = int(m.group(1)) if m.group(1) else 0
        seconds = int(m.group(2)) if m.group(2) else 0
        return f"{minutes:02d}:{seconds:02d}"
    return duration

def clean_title(title):
    if not isinstance(title, str):
        return title
    s = re.sub(r"Pt\. ", "", title)
    s = re.sub(r"\d+(\.\d+)?", "", s)
    s = re.sub(r"[+-]?\d+", "", s)
    return s

def get_album_cover_art(album_id, token):
    """Fetch album cover art URL from /albums/{id}/relationships/coverArt endpoint."""
    if not album_id:
        return None
    
    headers = {"Authorization": f"Bearer {token}"}
    url = f"{BASE_URL}/albums/{album_id}/relationships/coverArt"

    try:
        # 1) Simple format (may return items[])
        resp = requests.get(url, headers=headers, params={"countryCode": COUNTRY_CODE, "include": "coverArt"})
        if resp.status_code == 200:
            payload = resp.json()
            
            # Try items array
            items = payload.get("items", [])
            if items and len(items) > 0:
                url_attr = items[0].get("url")
                if url_attr:
                    return url_attr
            
            # Try alternative keys in items
            if items and len(items) > 0:
                url_attr = items[0].get("imageUrl") or items[0].get("thumbnail")
                if url_attr:
                    return url_attr

        # 2) JSON:API format with Accept header (returns included[] when include=coverArt)
        headers_jsonapi = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.api+json"}
        resp = requests.get(url, headers=headers_jsonapi, params={"countryCode": COUNTRY_CODE, "include": "coverArt"})
        if resp.status_code == 200:
            payload = resp.json()
            
            # Try included array (JSON:API format)
            for inc in payload.get("included", []):
                attrs = inc.get("attributes", {})
                # Prefer files[0].href if available
                files = attrs.get("files") or []
                if isinstance(files, list) and files:
                    href = files[0].get("href")
                    if href:
                        return href
                # Fallback to other url fields
                url_attr = attrs.get("url") or attrs.get("imageUrl") or attrs.get("thumbnail")
                if url_attr:
                    return url_attr
            
            # Try data array - get cover_id and fetch it
            data_items = payload.get("data", [])
            if data_items and len(data_items) > 0:
                cover_id = data_items[0].get("id")
                if cover_id:
                    # Fetch the cover art resource directly
                    for endpoint in [f"{BASE_URL}/coverArts/{cover_id}", f"{BASE_URL}/coverArt/{cover_id}"]:
                        cover_resp = requests.get(endpoint, headers=headers_jsonapi, params={"countryCode": COUNTRY_CODE})
                        if cover_resp.status_code == 200:
                            cover_data = cover_resp.json()
                            # Try JSON:API format
                            attrs = cover_data.get("data", {}).get("attributes", {})
                            files = attrs.get("files") or []
                            if isinstance(files, list) and files:
                                href = files[0].get("href")
                                if href:
                                    return href
                            url_attr = attrs.get("url") or attrs.get("imageUrl")
                            if url_attr:
                                return url_attr
                            # Try simple format
                            url_attr = cover_data.get("url") or cover_data.get("imageUrl")
                            if url_attr:
                                return url_attr
    except Exception:
        pass
    
    return None

def get_album_info_and_cover(track_id, token):
    """Fetch album title, album ID, and cover art URL in one call."""
    headers = {"Authorization": f"Bearer {token}"}
    
    album_id = None
    album_title = None
    cover_art = None
    
    rel_url = f"{BASE_URL}/tracks/{track_id}/relationships/albums"
    try:
        resp = requests.get(rel_url, headers=headers, params={"countryCode": COUNTRY_CODE})
        if resp.status_code == 200:
            payload = resp.json()
            
            # Try items array
            items = payload.get("items", [])
            if items and len(items) > 0:
                album_id = items[0].get("id")
                album_title = items[0].get("title")
            
            # Try JSON:API format if items not found
            if not album_id:
                included = payload.get("included", [])
                if included:
                    first = included[0]
                    attrs = first.get("attributes", {})
                    album_title = attrs.get("title")
                    album_id = first.get("id")
                
                if not album_id:
                    data_items = payload.get("data", [])
                    if data_items:
                        album_id = data_items[0].get("id")
                        if album_id:
                            # Fetch album title separately
                            album_resp = requests.get(f"{BASE_URL}/albums/{album_id}", headers=headers, params={"countryCode": COUNTRY_CODE})
                            if album_resp.status_code == 200:
                                album_data = album_resp.json()
                                album_title = album_data.get("title") or album_data.get("data", {}).get("attributes", {}).get("title")
    except Exception:
        pass
    
    # Get cover art if we have album_id
    if album_id:
        cover_art = get_album_cover_art(album_id, token)
    
    return album_title, album_id, cover_art

def get_artist_name(track_id, token):
    """Fetch artist name(s) via the track -> artists relationship."""
    rel_url = f"{BASE_URL}/tracks/{track_id}/relationships/artists"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.api+json"}
    resp = requests.get(rel_url, headers=headers, params={"countryCode": COUNTRY_CODE})
    if resp.status_code != 200:
        return None
    payload = resp.json()
    names = []
    
    included = payload.get("included", [])
    for a in included:
        if a.get("type") == "artists":
            name = a.get("attributes", {}).get("name")
            if name:
                names.append(name)
    
    if not names:
        for item in payload.get("data", []):
            artist_id = item.get("id")
            if artist_id:
                artist_resp = requests.get(f"{BASE_URL}/artists/{artist_id}", headers=headers, params={"countryCode": COUNTRY_CODE})
                if artist_resp.status_code == 200:
                    name = artist_resp.json().get("data", {}).get("attributes", {}).get("name")
                    if name:
                        names.append(name)
    
    return ", ".join(names) if names else "Unknown Artist"

def get_top_tracks(token):
    """Fetch up to LIMIT tracks from searchResults query and enrich each track."""
    tracks = []
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.api+json"}
    url = f"{BASE_URL}/searchResults/{quote(SEARCH_QUERY)}/relationships/tracks"
    params = {"countryCode": COUNTRY_CODE, "limit": PAGE_LIMIT, "include": "tracks"}

    while len(tracks) < LIMIT and url:
        response = requests.get(url, headers=headers, params=params if "page" not in url else None)
        if response.status_code != 200:
            print(f"❌ Failed to fetch tracks: {response.text}")
            break

        data = response.json()
        included = data.get("included", [])

        for item in included:
            if item.get("type") != "tracks":
                continue
            attr = item.get("attributes", {})
            track_id = item.get("id")
            if not track_id:
                continue

            title = attr.get("title")
            title = clean_title(title) if isinstance(title, str) else title
            duration = iso_to_mmss(attr.get("duration", "N/A"))

            # Per-track enrichment: album title, album id, artist name(s), cover art
            album_title, album_id, cover_art = get_album_info_and_cover(track_id, token)
            artist = get_artist_name(track_id, token)

            tracks.append({
                "ID": track_id,
                "Title": title,
                "Artist": artist,
                "Album": album_title,
                "Duration": duration,
                "Thumbnail": cover_art
            })

            

            if len(tracks) >= LIMIT:
                break

            time.sleep(0.1)  # small delay to avoid rate limiting

        next_link = data.get("links", {}).get("next")
        if next_link and len(tracks) < LIMIT:
            url = next_link if next_link.startswith("http") else f"{BASE_URL}{next_link}"
            params = None
        else:
            url = None

    return tracks

def main():
    token = generate_token()
    tracks = get_top_tracks(token)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(tracks, f, indent=4, ensure_ascii=False)

    print(f"✅ Total tracks saved: {len(tracks)} to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
