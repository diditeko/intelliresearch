"""
Web Scraper Tool - BeautifulSoup content extraction

Extracts clean text content from web pages for deeper analysis
beyond search snippets. Used by Research Agent for deep dives.

Usage:
    scraper = WebScraperTool()
    result = scraper.scrape("https://example.com/article")
    results = scraper.scrape_multiple(["url1", "url2"])
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# Default headers to avoid 403s
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}

# Tags to remove (navigation, scripts, ads, etc.)
REMOVE_TAGS = [
    "script", "style", "nav", "footer", "header", "aside",
    "iframe", "noscript", "form", "button", "svg",
]

# Content-bearing tags to prioritize
CONTENT_TAGS = ["article", "main", "section", "div"]


class WebScraperTool:
    """
    Web scraper for extracting clean text from web pages.

    Features:
    - Strips non-content elements (nav, ads, scripts)
    - Extracts title, meta description, main content
    - Handles common error cases gracefully
    - Rate-limit friendly with configurable timeout
    """

    name = "web_scraper"

    def __init__(
        self,
        timeout: int = 15,
        max_content_length: int = 5000,
        headers: Optional[Dict[str, str]] = None,
    ):
        """
        Initialize web scraper.

        Args:
            timeout: Request timeout in seconds
            max_content_length: Max chars to extract per page
            headers: Custom HTTP headers
        """
        self.timeout = timeout
        self.max_content_length = max_content_length
        self.headers = headers or DEFAULT_HEADERS
        self.session = requests.Session()
        self.session.headers.update(self.headers)

        logger.info(f"WebScraperTool initialized (timeout={timeout}s, max={max_content_length} chars)")

    def scrape(self, url: str) -> Dict[str, Any]:
        """
        Scrape a single URL and extract clean content.

        Args:
            url: URL to scrape

        Returns:
            Dict with title, content, url, meta_description, word_count, timestamp
        """
        if not url or not url.startswith(("http://", "https://")):
            logger.warning(f"Invalid URL: {url}")
            return self._error_result(url, "Invalid URL")

        try:
            logger.info(f"Scraping: {url[:80]}...")

            response = self.session.get(url, timeout=self.timeout, allow_redirects=True)
            response.raise_for_status()

            # Check content type
            content_type = response.headers.get("Content-Type", "")
            if "text/html" not in content_type and "application/xhtml" not in content_type:
                logger.warning(f"Non-HTML content type: {content_type}")
                return self._error_result(url, f"Non-HTML content: {content_type}")

            soup = BeautifulSoup(response.text, "html.parser")

            # Extract components
            title = self._extract_title(soup)
            meta_desc = self._extract_meta_description(soup)
            content = self._extract_content(soup)

            word_count = len(content.split())

            logger.info(f"  Extracted {word_count} words from: {title[:60]}")

            return {
                "title": title,
                "content": content[:self.max_content_length],
                "url": url,
                "meta_description": meta_desc,
                "word_count": word_count,
                "timestamp": datetime.now().isoformat(),
                "success": True,
            }

        except requests.Timeout:
            logger.warning(f"Timeout scraping {url}")
            return self._error_result(url, "Request timed out")
        except requests.HTTPError as e:
            logger.warning(f"HTTP error {e.response.status_code} for {url}")
            return self._error_result(url, f"HTTP {e.response.status_code}")
        except requests.ConnectionError:
            logger.warning(f"Connection failed for {url}")
            return self._error_result(url, "Connection failed")
        except Exception as e:
            logger.error(f"Scraping failed for {url}: {str(e)}")
            return self._error_result(url, str(e))

    def scrape_multiple(self, urls: List[str]) -> List[Dict[str, Any]]:
        """
        Scrape multiple URLs.

        Args:
            urls: List of URLs to scrape

        Returns:
            List of scrape results
        """
        results = []
        for url in urls:
            result = self.scrape(url)
            results.append(result)
        return results

    def invoke(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        LangChain-compatible invoke interface.

        Args:
            input_data: Dict with "url" or "urls" key

        Returns:
            Scrape result(s)
        """
        if "urls" in input_data:
            return {"results": self.scrape_multiple(input_data["urls"])}
        elif "url" in input_data:
            return self.scrape(input_data["url"])
        else:
            return self._error_result("", "No 'url' or 'urls' provided in input")

    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract page title"""
        # Try <title> tag
        title_tag = soup.find("title")
        if title_tag and title_tag.string:
            return title_tag.string.strip()

        # Try <h1>
        h1 = soup.find("h1")
        if h1:
            return h1.get_text(strip=True)

        # Try og:title meta
        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            return og_title["content"].strip()

        return "Untitled"

    def _extract_meta_description(self, soup: BeautifulSoup) -> str:
        """Extract meta description"""
        # Standard meta description
        meta = soup.find("meta", attrs={"name": "description"})
        if meta and meta.get("content"):
            return meta["content"].strip()

        # Open Graph description
        og_desc = soup.find("meta", property="og:description")
        if og_desc and og_desc.get("content"):
            return og_desc["content"].strip()

        return ""

    def _extract_content(self, soup: BeautifulSoup) -> str:
        """
        Extract main text content from the page.

        Strategy:
        1. Remove non-content tags (script, style, nav, etc.)
        2. Try to find <article> or <main> for focused content
        3. Fall back to <body> with cleaning
        """
        # Remove unwanted tags
        for tag_name in REMOVE_TAGS:
            for tag in soup.find_all(tag_name):
                tag.decompose()

        # Try focused content containers first
        for container_tag in ["article", "main"]:
            container = soup.find(container_tag)
            if container:
                text = container.get_text(separator="\n", strip=True)
                if len(text) > 200:
                    return self._clean_text(text)

        # Try content divs with common class names
        content_classes = ["content", "article", "post", "entry", "main-content", "article-body"]
        for cls in content_classes:
            container = soup.find("div", class_=lambda c: c and cls in c.lower() if c else False)
            if container:
                text = container.get_text(separator="\n", strip=True)
                if len(text) > 200:
                    return self._clean_text(text)

        # Fallback: full body
        body = soup.find("body")
        if body:
            return self._clean_text(body.get_text(separator="\n", strip=True))

        return self._clean_text(soup.get_text(separator="\n", strip=True))

    def _clean_text(self, text: str) -> str:
        """Clean extracted text"""
        lines = text.split("\n")
        cleaned = []
        for line in lines:
            line = line.strip()
            # Skip very short lines (likely UI elements)
            if len(line) < 3:
                continue
            # Skip lines that look like navigation
            if line.count("|") > 3 or line.count("►") > 0:
                continue
            cleaned.append(line)

        return "\n".join(cleaned)

    def _error_result(self, url: str, error: str) -> Dict[str, Any]:
        """Create an error result dict"""
        return {
            "title": "",
            "content": "",
            "url": url,
            "meta_description": "",
            "word_count": 0,
            "timestamp": datetime.now().isoformat(),
            "success": False,
            "error": error,
        }
