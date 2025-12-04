import json
import requests
from fastapi import FastAPI, HTTPException
from bs4 import BeautifulSoup
from fastapi.middleware.cors import CORSMiddleware
from flask import Flask, request, send_file, jsonify
from flask_cors import CORS



app = Flask(__name__)

 
app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})
# -------------------------------------------------------
# 1) Scrape Vijay recent image (from Bing Images)
# -------------------------------------------------------
@app.get("/vijay/image")
def get_vijay_image():
    url = "https://www.bing.com/images/search?q=actor+thalapathy+vijay&form=HDRSC2"
    
    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    r = requests.get(url, headers=headers)

    if r.status_code != 200:
        raise HTTPException(status_code=500, detail="Unable to fetch images.")

    soup = BeautifulSoup(r.text, "html.parser")

    hq_links = []
    containers = soup.find_all("a", class_="iusc")

    for tag in containers:
        try:
            meta_data = tag.get("m")
            if meta_data:
                json_obj = json.loads(meta_data)
                murl = json_obj.get("murl")  # HQ image URL
                if murl and murl.startswith("http"):
                    hq_links.append(murl)
        except:
            pass

    if not hq_links:
        raise HTTPException(status_code=404, detail="No high-quality images found.")
    
    return {
        "success": 200,
        "message": {
            "id": 1,
            "image_url": hq_links
        }
    }
    # return {
    #     "count": len(hq_links),
    #     "high_quality_images": hq_links
    # }


# -------------------------------------------------------
# 2) Scrape Vijay recent news (Google News RSS)
# -------------------------------------------------------
@app.get("/vijay/news")
def get_vijay_news(limit: int = 30):
    rss_url = "https://news.google.com/rss/search?q=actor+Thalapathy+vijay&hl=ta-IN&gl=IN&ceid=IN:ta"

    try:
        r = requests.get(rss_url, timeout=10)
    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=f"Error fetching news: {e}")

    if r.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Unable to fetch news. Status: {r.status_code}")

    # Try XML parser first, fall back to HTML if xml parser is not available
    try:
        soup = BeautifulSoup(r.text, "xml")
    except Exception:
        soup = BeautifulSoup(r.text, "html.parser")

    items = soup.find_all("item")[:limit]

    if not items:
        raise HTTPException(status_code=404, detail="No news items found.")

    news_list = []

    for item in items:
        # ---------- Title ----------
        title_tag = item.find("title")
        title = title_tag.get_text(strip=True) if title_tag else ""

        # ---------- Date ----------
        date_tag = item.find("pubDate") or item.find("pubdate")
        published = date_tag.get_text(strip=True) if date_tag else ""

        # ---------- Link (from description <a href="">) ----------
        link = ""
        desc = item.find("description")
        if desc:
            desc_soup = BeautifulSoup(desc.get_text(), "html.parser")
            a_tag = desc_soup.find("a")
            if a_tag and a_tag.has_attr("href"):
                link = a_tag["href"]

        # ---------- Source ----------
        source_tag = item.find("source")
        source = source_tag.get_text(strip=True) if source_tag else ""

        # ---------- Image (if present) ----------
        # Google News often uses <media:content> or sometimes <enclosure>
        img = None
        media_tag = item.find("media:content")
        if media_tag and media_tag.has_attr("url"):
            img = media_tag["url"]
        else:
            enclosure = item.find("enclosure")
            if enclosure and enclosure.has_attr("url"):
                img = enclosure["url"]

        news_list.append({
            "title": title,
            "link": link,
            "published": published,
            "img": img,       # will be None if feed has no image
            "source": source, # always string, "" if not present
        })

    return {
        "total_results": len(news_list),
        "articles": news_list
    }
@app.get("/vijay/videos")
def get_vijay_videos(q: str = "letest thalapathy vijay news", limit: int = 20):
    search_query = q.replace(" ", "+")
    url = f"https://www.youtube.com/results?search_query={search_query}"

    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    try:
        r = requests.get(url, headers=headers, timeout=10)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed fetching YouTube: {e}")

    if r.status_code != 200:
        raise HTTPException(status_code=500, detail="YouTube did not respond.")

    # Parse HTML
    soup = BeautifulSoup(r.text, "html.parser")

    # Find the ytInitialData script
    scripts = soup.find_all("script")
    initial_data_script = None

    for script in scripts:
        if "ytInitialData" in script.text:
            initial_data_script = script.text
            break

    if not initial_data_script:
        raise HTTPException(status_code=500, detail="Unable to parse YouTube data.")

    # Extract JSON from script
    try:
        json_str = initial_data_script.split("var ytInitialData = ")[1].split("};")[0] + "}"
        data = json.loads(json_str)
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to load YouTube JSON.")

    # Extract videos
    videos = []

    try:
        contents = (
            data["contents"]["twoColumnSearchResultsRenderer"]
            ["primaryContents"]["sectionListRenderer"]["contents"]
        )
    except KeyError:
        raise HTTPException(status_code=500, detail="YouTube changed its layout.")

    for section in contents:
        items = section.get("itemSectionRenderer", {}).get("contents", [])
        for item in items:
            video = item.get("videoRenderer")
            if not video:
                continue

            video_id = video.get("videoId")
            title = video.get("title", {}).get("runs", [{}])[0].get("text", "")
            thumbnail = video.get("thumbnail", {}).get("thumbnails", [{}])[-1].get("url", "")
            channel = video.get("ownerText", {}).get("runs", [{}])[0].get("text", "")
            published = video.get("publishedTimeText", {}).get("simpleText", "")

            videos.append({
                "id": video_id,
                "title": title,
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "thumbnail": thumbnail,
                "channel": channel,
                "published_at": published
            })

    return {
        "total_results": len(videos[:limit]),
        "videos": videos[:limit]
    }

if __name__ == "__main__":
    app.run()
