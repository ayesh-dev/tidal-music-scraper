import requests
import base64
import json
import time
import re
import os
from urllib.parse import quote
from dotenv import load_dotenv
from top_tracks import iso_to_mmss, get_artist_name

# Load environment variables
load_dotenv()

# -------------------- CONFIG --------------------
CLIENT_ID = os.getenv("TIDAL_CLIENT_ID", "replace with your api key")
CLIENT_SECRET = os.getenv("TIDAL_CLIENT_SECRET", "replace with your api key")
SEARCH_QUERY = "top albums"
QUERIES = [
    "top albums",
    "popular albums",
    "best albums",
    "trending albums",
    "top 50 albums",
]
COUNTRY_CODE = "US"
OUTPUT_FILE = "top_albums.json"
LIMIT = 3  # Top 50 albums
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

# -------------------- FILTER HELPERS --------------------
def _is_indian_from_attrs(attrs: dict) -> bool:
    """Check fields indicating Indian origin/country or Bollywood-related genres/labels."""
    if not isinstance(attrs, dict):
        return False
    candidates = [
        attrs.get("countryCode"),
        attrs.get("country"),
        attrs.get("origin"),
        attrs.get("nationality"),
    ]
    for c in candidates:
        if not c:
            continue
        if isinstance(c, str):
            val = c.strip().lower()
            if val in ("in", "india", "indian"):
                return True
    # Genre / tag / language signals
    genre_vals = []
    for key in ("genre", "genres", "tags", "language", "languages"):
        v = attrs.get(key)
        if isinstance(v, str):
            genre_vals.append(v.lower())
        elif isinstance(v, list):
            genre_vals.extend([str(x).lower() for x in v])
    bolly_keywords = {"bollywood", "indian", "hindi", "hindustani", "desi", "bhangra"}
    for text in genre_vals:
        for kw in bolly_keywords:
            if kw in text:
                return True
    # Label / copyright hints (common Indian labels)
    label_texts = []
    for key in ("label", "copyright", "copyrightLine", "publisher"):
        v = attrs.get(key)
        if isinstance(v, str):
            label_texts.append(v.lower())
    label_keywords = {"t-series", "saregama", "zee music", "tips music", "eros"}
    for text in label_texts:
        for kw in label_keywords:
            if kw in text:
                return True
    return False

def _is_bollywood_title(title: str) -> bool:
    """Detect Bollywood/Indian-related keywords in the album title."""
    if not isinstance(title, str) or not title:
        return False
    t = title.strip().lower()
    keywords = {
        "bollywood",
        "hindi",
        "hindustani",
        "desi",
        "bhangra",
    }
    return any(k in t for k in keywords)

def album_is_indian(album_id: str, token: str) -> bool:
    """Return True if any artist on the album appears to be Indian."""
    if not album_id:
        return False
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.api+json"}
    rel_url = f"{BASE_URL}/albums/{album_id}/relationships/artists"
    try:
        resp = requests.get(rel_url, headers=headers, params={"countryCode": COUNTRY_CODE})
        if resp.status_code != 200:
            return False
        payload = resp.json()
        # Inspect included with artist attributes
        for inc in payload.get("included", []):
            if inc.get("type") == "artists" and _is_indian_from_attrs(inc.get("attributes", {})):
                return True
        # Inspect data entries by fetching artist resources
        for item in payload.get("data", []):
            artist_id = item.get("id")
            if not artist_id:
                continue
            a_resp = requests.get(f"{BASE_URL}/artists/{artist_id}", headers=headers, params={"countryCode": COUNTRY_CODE})
            if a_resp.status_code == 200:
                a_payload = a_resp.json()
                attrs = a_payload.get("data", {}).get("attributes", {})
                if _is_indian_from_attrs(attrs):
                    return True
        # Fallback: items array may carry minimal info
        for it in payload.get("items", []):
            if _is_indian_from_attrs(it):
                return True
    except Exception:
        return False
    return False
# --------------------------------------------------------

def get_album_cover_art(album_id, token):
    """Fetch album cover art href from /albums/{id}/relationships/coverArt endpoint."""
    if not album_id:
        return None
    
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.api+json"}
    url = f"{BASE_URL}/albums/{album_id}/relationships/coverArt"
    
    try:
        resp = requests.get(url, headers=headers, params={"countryCode": COUNTRY_CODE, "include": "coverArt"})
        if resp.status_code == 200:
            payload = resp.json()
            
            # Try JSON:API format with included array
            included = payload.get("included", [])
            for inc in included:
                attrs = inc.get("attributes", {})
                # Look for files array with href
                files = attrs.get("files") or []
                if isinstance(files, list) and files:
                    href = files[0].get("href")
                    if href:
                        return href
                # Fallback to other url fields
                url_attr = attrs.get("url") or attrs.get("imageUrl") or attrs.get("thumbnail")
                if url_attr:
                    return url_attr
            
            # Try data array to get cover_id
            data_items = payload.get("data", [])
            if data_items and len(data_items) > 0:
                cover_id = data_items[0].get("id")
                if cover_id:
                    # Fetch the cover art resource directly
                    for endpoint in [f"{BASE_URL}/coverArts/{cover_id}", f"{BASE_URL}/coverArt/{cover_id}"]:
                        cover_resp = requests.get(endpoint, headers=headers, params={"countryCode": COUNTRY_CODE})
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
            
            # Try simple format (items array)
            items = payload.get("items", [])
            if items and len(items) > 0:
                url_attr = items[0].get("href") or items[0].get("url") or items[0].get("imageUrl")
                if url_attr:
                    return url_attr
    except Exception:
        pass
    
    return None

def get_album_artists(album_id, token):
    """Fetch artist name(s) via the album -> artists relationship."""
    if not album_id:
        return "Unknown Artist"
    
    rel_url = f"{BASE_URL}/albums/{album_id}/relationships/artists"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.api+json"}
    
    try:
        resp = requests.get(rel_url, headers=headers, params={"countryCode": COUNTRY_CODE})
        if resp.status_code != 200:
            return "Unknown Artist"
        
        payload = resp.json()
        names = []
        
        # Try included array (JSON:API format)
        included = payload.get("included", [])
        for a in included:
            if a.get("type") == "artists":
                name = a.get("attributes", {}).get("name")
                if name:
                    names.append(name)
        
        # If no names found, try fetching from data array
        if not names:
            data_items = payload.get("data", [])
            for item in data_items:
                artist_id = item.get("id")
                if artist_id:
                    artist_resp = requests.get(f"{BASE_URL}/artists/{artist_id}", headers=headers, params={"countryCode": COUNTRY_CODE})
                    if artist_resp.status_code == 200:
                        artist_data = artist_resp.json()
                        name = artist_data.get("data", {}).get("attributes", {}).get("name")
                        if name:
                            names.append(name)
        
        # Try items array as fallback
        if not names:
            items = payload.get("items", [])
            for item in items:
                name = item.get("name")
                if name:
                    names.append(name)
        
        return ", ".join(names) if names else "Unknown Artist"
    except Exception:
        return "Unknown Artist"

def get_album_tracks(album_id, token):
    """Fetch tracks from album using /albums/{id}/relationships/items - get id, title, duration"""
    tracks = []
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.api+json"}
    url = f"{BASE_URL}/albums/{album_id}/relationships/items"
    params = {"countryCode": COUNTRY_CODE, "limit": PAGE_LIMIT, "include": "items"}

    while url:
        response = requests.get(url, headers=headers, params=params if "page" not in url else None)
        if response.status_code != 200:
            print(f"❌ Failed to fetch tracks for album {album_id}: {response.text}")
            break

        data = response.json()
        included = data.get("included", [])
        
        # Process included array (JSON:API format) - tracks are here with type "tracks"
        for item in included:
            # Check for tracks type
            if item.get("type") == "tracks":
                attr = item.get("attributes", {})
                track_id = item.get("id")
                if not track_id:
                    continue

                # Extract title and duration from attributes
                title = attr.get("title")
                duration_raw = attr.get("duration", "N/A")
                duration = iso_to_mmss(duration_raw)
                
                # Get artist name for the track using function from top_tracks.py (robust to connection errors)
                try:
                    artist = get_artist_name(track_id, token)
                except Exception:
                    artist = "Unknown Artist"

                tracks.append({
                    "ID": track_id,
                    "Title": title,
                    "Artist": artist,
                    "Duration": duration
                })
                time.sleep(0.1)

        next_link = data.get("links", {}).get("next")
        if next_link:
            url = next_link if next_link.startswith("http") else f"{BASE_URL}{next_link}"
            params = None
        else:
            url = None

    return tracks

def get_top_albums(token):
    """Fetch up to LIMIT albums from searchResults query and enrich each album."""
    albums = []
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.api+json"}
    url = f"{BASE_URL}/searchResults/{quote(SEARCH_QUERY)}/relationships/albums"
    params = {"countryCode": COUNTRY_CODE, "limit": PAGE_LIMIT, "include": "albums"}

    while len(albums) < LIMIT and url:
        response = requests.get(url, headers=headers, params=params if "page" not in url else None)
        if response.status_code != 200:
            print(f"❌ Failed to fetch albums: {response.text}")
            break

        data = response.json()
        included = data.get("included", [])

        for item in included:
            if item.get("type") != "albums":
                continue
            
            attr = item.get("attributes", {})
            album_id = item.get("id")
            if not album_id:
                continue

            title = attr.get("title")
            
            # If title not in attributes, try to get it from data
            if not title:
                data_items = data.get("data", [])
                for data_item in data_items:
                    if data_item.get("id") == album_id:
                        title = data_item.get("attributes", {}).get("title") or data_item.get("title")
                        break

            # Enrich album with cover art and artist name
            cover_art = get_album_cover_art(album_id, token)
            artist = get_album_artists(album_id, token)
            
            # Fetch tracks for this album
            print(f"📀 Fetching tracks for album: {title} ({album_id})")
            tracks = get_album_tracks(album_id, token)
            
            albums.append({
                "Thumbnail": cover_art,
                "Title": title,
                "Artist": artist,
                "Tracks": tracks
            })
            
            print(f"✅ Album '{title}': {len(tracks)} tracks found")

            if len(albums) >= LIMIT:
                break

            time.sleep(0.1)  # small delay to avoid rate limiting

        next_link = data.get("links", {}).get("next")
        if next_link and len(albums) < LIMIT:
            url = next_link if next_link.startswith("http") else f"{BASE_URL}{next_link}"
            params = None
        else:
            url = None

    return albums

def get_top_albums_filtered(token):
    """Fetch up to LIMIT albums by aggregating across multiple queries and skip Indian/Bollywood content.
    Keeps existing enrichments: cover art, artist names, and tracks.
    """
    albums = []
    seen_ids = set()
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.api+json"}

    for query in QUERIES:
        if len(albums) >= LIMIT:
            break
        url = f"{BASE_URL}/searchResults/{quote(query)}/relationships/albums"
        params = {"countryCode": COUNTRY_CODE, "limit": PAGE_LIMIT, "include": "albums"}

        while len(albums) < LIMIT and url:
            response = requests.get(url, headers=headers, params=params if "page" not in url else None)
            if response.status_code != 200:
                print(f"❌ Failed to fetch albums for query '{query}': {response.text}")
                break

            data = response.json()
            included = data.get("included", [])

            # Process 'included' albums first
            for item in included:
                if len(albums) >= LIMIT:
                    break
                if item.get("type") != "albums":
                    continue

                attr = item.get("attributes", {})
                album_id = item.get("id")
                if not album_id or album_id in seen_ids:
                    continue

                title = attr.get("title")
                # If title not in attributes, try to get it from data
                if not title:
                    for data_item in data.get("data", []):
                        if data_item.get("id") == album_id:
                            title = data_item.get("attributes", {}).get("title") or data_item.get("title")
                            break

                # Title-based Bollywood filter
                if _is_bollywood_title(title or ""):
                    print(f"⏭️ Skipping Indian/Bollywood album (title): {title or '(unknown title)'} ({album_id})")
                    continue

                # Attribute-based Indian/Bollywood filter
                if _is_indian_from_attrs(attr):
                    print(f"⏭️ Skipping Indian/Bollywood album (attr): {title or '(unknown title)'} ({album_id})")
                    continue

                # Artist-level Indian filter
                if album_is_indian(album_id, token):
                    print(f"⏭️ Skipping Indian/Bollywood album (artist): {title or '(unknown title)'} ({album_id})")
                    continue

                # Enrich album with cover art, artist names, and tracks
                cover_art = get_album_cover_art(album_id, token)
                artist = get_album_artists(album_id, token)
                print(f"📀 Fetching tracks for album: {title} ({album_id})")
                tracks = get_album_tracks(album_id, token)

                albums.append({
                    "Thumbnail": cover_art,
                    "Title": title,
                    "Artist": artist,
                    "Tracks": tracks
                })
                seen_ids.add(album_id)

                print(f"✅ Album '{title}': {len(tracks)} tracks found")

            # Also process 'data' array
            for data_item in data.get("data", []):
                if len(albums) >= LIMIT:
                    break
                album_id = data_item.get("id")
                if not album_id or album_id in seen_ids:
                    continue
                attr = data_item.get("attributes", {})
                title = attr.get("title") or data_item.get("title")

                # Title-based Bollywood filter
                if _is_bollywood_title(title or ""):
                    print(f"⏭️ Skipping Indian/Bollywood album (title): {title or '(unknown title)'} ({album_id})")
                    continue

                # Attribute-based Indian/Bollywood filter
                if _is_indian_from_attrs(attr):
                    print(f"⏭️ Skipping Indian/Bollywood album (attr): {title or '(unknown title)'} ({album_id})")
                    continue

                # Artist-level Indian filter
                if album_is_indian(album_id, token):
                    print(f"⏭️ Skipping Indian/Bollywood album (artist): {title or '(unknown title)'} ({album_id})")
                    continue

                # Enrich album with cover art, artist names, and tracks
                cover_art = get_album_cover_art(album_id, token)
                artist = get_album_artists(album_id, token)
                print(f"📀 Fetching tracks for album: {title} ({album_id})")
                tracks = get_album_tracks(album_id, token)

                albums.append({
                    "Thumbnail": cover_art,
                    "Title": title,
                    "Artist": artist,
                    "Tracks": tracks
                })
                seen_ids.add(album_id)

                print(f"✅ Album '{title}': {len(tracks)} tracks found")

            next_link = data.get("links", {}).get("next")
            if next_link and len(albums) < LIMIT:
                url = next_link if next_link.startswith("http") else f"{BASE_URL}{next_link}"
                params = None
            else:
                url = None

            time.sleep(0.1)

            if len(albums) >= LIMIT:
                break

        # end while url

    # Enforce the LIMIT exactly
    if len(albums) > LIMIT:
        albums = albums[:LIMIT]
    return albums

def main():
    token = generate_token()
    # Use filtered aggregator to ensure 50 non-Indian/Bollywood albums
    albums = get_top_albums_filtered(token)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(albums, f, indent=4, ensure_ascii=False)

    print(f"✅ Total albums saved: {len(albums)} to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()

