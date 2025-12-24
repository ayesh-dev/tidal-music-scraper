# Top Tracks & Albums Scraper

A Python tool for fetching and enriching top music tracks and albums from Tidal's API, with optional YouTube URL integration.

## 📋 Description

This project provides scripts to:
- Fetch top tracks and albums from Tidal's OpenAPI
- Enrich data with artist names, album information, cover art thumbnails, and track durations
- Optionally add YouTube URLs to tracks using YouTube Data API
- Filter out Indian/Bollywood content from album searches
- Export data as structured JSON files

## ✨ Features

- **Top Tracks Scraper**: Fetches up to 200 top tracks with full metadata
- **Top Albums Scraper**: Fetches top albums with complete track listings
- **Data Enrichment**: Automatically adds cover art, artist names, and album information
- **YouTube Integration**: Optional script to add YouTube video URLs to tracks
- **Content Filtering**: Filters out Indian/Bollywood content from album searches
- **JSON Export**: Clean, structured JSON output for easy integration

## 🚀 Getting Started

### Prerequisites

- Python 3.7+
- Tidal API credentials (Client ID and Client Secret)
- YouTube Data API key (optional, for YouTube URL integration)

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd top_tracks
```

2. Install required dependencies:
```bash
pip install requests python-dotenv
```

3. Set up environment variables:
   - Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
   - Edit `.env` and add your API credentials:
   ```env
   # Tidal API Credentials
   TIDAL_CLIENT_ID=replace with your api key
   TIDAL_CLIENT_SECRET=replace with your api key
   
   # YouTube API Keys
   YOUTUBE_API_KEY=replace with your api key
   YOUTUBE_API_KEY_2=replace with your api key
   YOUTUBE_API_KEY_3=replace with your api key
   ```

### Configuration

All API credentials are stored in the `.env` file for security. The `.env` file is automatically ignored by git to prevent accidental exposure of your API keys.

**Note:** Make sure to never commit your `.env` file to version control!

## 📖 Usage

### Fetch Top Tracks

Run the main tracks scraper:
```bash
python top_tracks.py
```

This will:
- Fetch up to 200 top tracks from Tidal
- Enrich each track with artist, album, duration, and cover art
- Save results to `top_tracks.json`

### Fetch Top Albums

Run the albums scraper:
```bash
python top_albums.py
```

This will:
- Fetch top albums (configurable limit)
- Filter out Indian/Bollywood content
- Include all tracks for each album with metadata
- Save results to `top_albums.json`

### Add YouTube URLs

To add YouTube URLs to tracks:

**For albums:**
```bash
python script.py
```

**For tracks:**
```bash
python topTracksURLScript.py
```

**With title cleaning:**
```bash
python clean_track_title.py
```

## 📁 Project Structure

```
top_tracks/
├── top_tracks.py              # Main script for fetching top tracks
├── top_albums.py              # Main script for fetching top albums
├── script.py                  # Add YouTube URLs to album tracks
├── topTracksURLScript.py      # Add YouTube URLs to track list
├── clean_track_title.py       # Add YouTube URLs with title cleaning
├── track_regix.py            # Track regex utilities
├── top_tracks.json            # Output: Top tracks data
├── top_albums.json            # Output: Top albums data
└── README.md                  # This file
```

## 📊 Output Format

### Tracks Format
```json
{
    "ID": "track_id",
    "Title": "Track Title",
    "Artist": "Artist Name",
    "Album": "Album Name",
    "Duration": "MM:SS",
    "Thumbnail": "cover_art_url",
    "youtube_url": "https://youtube.com/watch?v=..." // optional
}
```

### Albums Format
```json
{
    "Thumbnail": "cover_art_url",
    "Title": "Album Title",
    "Artist": "Artist Name",
    "Tracks": [
        {
            "ID": "track_id",
            "Title": "Track Title",
            "Artist": "Artist Name",
            "Duration": "MM:SS"
        }
    ]
}
```

## ⚙️ Configuration Options

### Top Tracks (`top_tracks.py`)
- `LIMIT`: Maximum number of tracks to fetch (default: 200)
- `PAGE_LIMIT`: Results per page (default: 50)
- `SEARCH_QUERY`: Search query for tracks (default: "top tracks")
- `COUNTRY_CODE`: Country code for API requests (default: "US")

### Top Albums (`top_albums.py`)
- `LIMIT`: Maximum number of albums to fetch
- `PAGE_LIMIT`: Results per page (default: 50)
- `QUERIES`: List of search queries to aggregate results
- `COUNTRY_CODE`: Country code for API requests (default: "US")

## 🔧 Features Explained

### Data Enrichment
The scripts automatically enrich fetched data by:
- Fetching artist names via track/album relationships
- Retrieving album information and cover art
- Converting ISO 8601 durations to MM:SS format
- Handling multiple API response formats (JSON:API and simple)

### Content Filtering
The album scraper includes intelligent filtering to exclude:
- Albums with Indian/Bollywood keywords in titles
- Albums by artists with Indian origin/country codes
- Albums with Bollywood-related genres or labels

### Rate Limiting
Built-in delays (`time.sleep(0.1)`) between requests to avoid API rate limits.

## 📝 Notes

- API credentials are required for all scripts
- The scripts handle pagination automatically
- Error handling is included for network issues
- Output files are saved in UTF-8 encoding

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## 📄 License

This project is open source and available for personal use.

## ⚠️ Disclaimer

This project is for educational purposes. Make sure you comply with Tidal's and YouTube's Terms of Service when using their APIs.

