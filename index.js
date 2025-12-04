const express = require("express");
const cors = require("cors");
const axios = require("axios");
const cheerio = require("cheerio");

const app = express();
const PORT = process.env.PORT || 3000;

app.use(cors());
app.use(express.json());

// -------------------------------------------------------
// 1) Scrape Vijay recent image (from Bing Images)
// -------------------------------------------------------
app.get("/vijay/image", async (req, res) => {
  try {
    const url =
      "https://www.bing.com/images/search?q=actor+thalapathy+vijay&form=HDRSC2";

    const headers = {
      "User-Agent": "Mozilla/5.0",
    };

    const response = await axios.get(url, { headers });

    if (response.status !== 200) {
      return res
        .status(500)
        .json({ detail: "Unable to fetch images from Bing." });
    }

    const $ = cheerio.load(response.data);
    const hqLinks = [];

    $("a.iusc").each((_, el) => {
      try {
        const meta = $(el).attr("m");
        if (meta) {
          const obj = JSON.parse(meta);
          const murl = obj.murl;
          if (murl && murl.startsWith("http")) {
            hqLinks.push(murl);
          }
        }
      } catch (e) {
        // ignore malformed entries
      }
    });

    if (!hqLinks.length) {
      return res
        .status(404)
        .json({ detail: "No high-quality images found." });
    }

    return res.json({
      success: 200,
      message: {
        id: 1,
        image_url: hqLinks,
      },
    });
  } catch (err) {
    console.error(err);
    return res
      .status(500)
      .json({ detail: "Server error while fetching images." });
  }
});

// -------------------------------------------------------
// 2) Scrape Vijay recent news (Google News RSS)
// -------------------------------------------------------
app.get("/vijay/news", async (req, res) => {
  let limit = parseInt(req.query.limit || "30", 10);
  if (Number.isNaN(limit) || limit <= 0) limit = 30;

  const rssUrl =
    "https://news.google.com/rss/search?q=actor+Thalapathy+vijay&hl=ta-IN&gl=IN&ceid=IN:ta";

  try {
    const response = await axios.get(rssUrl, { timeout: 10000 });

    if (response.status !== 200) {
      return res.status(502).json({
        detail: `Unable to fetch news. Status: ${response.status}`,
      });
    }

    // Parse RSS as XML
    const $ = cheerio.load(response.data, { xmlMode: true });
    const items = $("item").slice(0, limit);

    if (!items.length) {
      return res.status(404).json({ detail: "No news items found." });
    }

    const newsList = [];

    items.each((_, item) => {
      const $item = $(item);

      const title = $item.find("title").text().trim() || "";
      const published =
        $item.find("pubDate").text().trim() ||
        $item.find("pubdate").text().trim() ||
        "";

      let link = "";
      const desc = $item.find("description").text();
      if (desc) {
        const $desc = cheerio.load(desc);
        const aTag = $desc("a").first();
        if (aTag && aTag.attr("href")) {
          link = aTag.attr("href");
        }
      }

      const source = $item.find("source").text().trim() || "";

      let img = null;
      const media = $item.find("media\\:content").first(); // escape colon
      if (media && media.attr("url")) {
        img = media.attr("url");
      } else {
        const enclosure = $item.find("enclosure").first();
        if (enclosure && enclosure.attr("url")) {
          img = enclosure.attr("url");
        }
      }

      newsList.push({
        title,
        link,
        published,
        img,
        source,
      });
    });

    return res.json({
      total_results: newsList.length,
      articles: newsList,
    });
  } catch (err) {
    console.error(err);
    return res.status(502).json({
      detail: `Error fetching news: ${err.message}`,
    });
  }
});

// -------------------------------------------------------
// 3) Scrape Vijay videos (YouTube results page)
// -------------------------------------------------------
app.get("/vijay/videos", async (req, res) => {
  const q = req.query.q || "letest thalapathy vijay news";
  let limit = parseInt(req.query.limit || "20", 10);
  if (Number.isNaN(limit) || limit <= 0) limit = 20;

  const searchQuery = q.replace(/ /g, "+");
  const url = `https://www.youtube.com/results?search_query=${searchQuery}`;

  const headers = {
    "User-Agent": "Mozilla/5.0",
  };

  try {
    const response = await axios.get(url, { headers, timeout: 10000 });

    if (response.status !== 200) {
      return res.status(500).json({ detail: "YouTube did not respond." });
    }

    const html = response.data;
    const match = html.match(/var ytInitialData = (.*?)};/s);
    if (!match) {
      return res
        .status(500)
        .json({ detail: "Unable to parse YouTube data." });
    }

    let data;
    try {
      data = JSON.parse(match[1] + "}");
    } catch (e) {
      console.error(e);
      return res
        .status(500)
        .json({ detail: "Failed to load YouTube JSON." });
    }

    let contents;
    try {
      contents =
        data.contents.twoColumnSearchResultsRenderer.primaryContents
          .sectionListRenderer.contents;
    } catch (e) {
      console.error(e);
      return res
        .status(500)
        .json({ detail: "YouTube changed its layout." });
    }

    const videos = [];

    contents.forEach((section) => {
      const items =
        section.itemSectionRenderer &&
        section.itemSectionRenderer.contents
          ? section.itemSectionRenderer.contents
          : [];

      items.forEach((item) => {
        const video = item.videoRenderer;
        if (!video) return;

        const videoId = video.videoId;
        const title =
          (video.title &&
            video.title.runs &&
            video.title.runs[0] &&
            video.title.runs[0].text) ||
          "";
        const thumbs =
          video.thumbnail &&
          video.thumbnail.thumbnails &&
          video.thumbnail.thumbnails.length
            ? video.thumbnail.thumbnails
            : [];
        const thumbnail = thumbs.length ? thumbs[thumbs.length - 1].url : "";
        const channel =
          (video.ownerText &&
            video.ownerText.runs &&
            video.ownerText.runs[0] &&
            video.ownerText.runs[0].text) ||
          "";
        const published =
          (video.publishedTimeText &&
            video.publishedTimeText.simpleText) ||
          "";

        videos.push({
          id: videoId,
          title,
          url: `https://www.youtube.com/watch?v=${videoId}`,
          thumbnail,
          channel,
          published_at: published,
        });
      });
    });

    const sliced = videos.slice(0, limit);

    return res.json({
      total_results: sliced.length,
      videos: sliced,
    });
  } catch (err) {
    console.error(err);
    return res.status(500).json({
      detail: `Failed fetching YouTube: ${err.message}`,
    });
  }
});

// -------------------------------------------------------
// Start server
// -------------------------------------------------------
app.listen(PORT, () => {
  console.log(`Server listening on port ${PORT}`);
});
