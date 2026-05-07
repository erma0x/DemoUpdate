from flask import Flask, render_template, jsonify
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from urllib.parse import urlparse
import re
import unicodedata
import requests
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from cachetools import TTLCache

app = Flask(__name__)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["30 per minute"]
)

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

ALLOWED_DOMAINS = {
    "ermano.it",
    "etruriadigitale.it",
    "github.io"
}

cache = TTLCache(maxsize=256, ttl=300)  # 5 minuti

def get_cache_key(url: str) -> str:
    return url.strip().lower()

TIMEOUT = 10
MAX_THREADS = 10
URLS_FILE = "urls.txt"

def is_allowed_domain(url: str) -> bool:

    try:
        hostname = urlparse(url).hostname

        if not hostname:
            return False

        hostname = hostname.lower()

        return any(
            hostname == d or hostname.endswith("." + d)
            for d in ALLOWED_DOMAINS
        )

    except Exception:
        return False

def load_urls():
    try:
        with open(URLS_FILE, "r", encoding="utf-8") as f:
            return [
                line.strip()
                for line in f
                if line.strip()
            ]

    except FileNotFoundError:
        return []


def fetch_title(url):

    original_url = url

    if not original_url.startswith(("http://", "https://")):
        original_url = "https://" + original_url

    # 🔒 WHITELIST DOMINI
    if not is_allowed_domain(original_url):
        return {
            "url": original_url,
            "domain": "-",
            "title": "Blocked (domain not allowed)",
            "status": "BLOCKED",
            "success": False
        }

    # 🔒 SSRF CHECK
    if not is_safe_url(original_url):
        return {
            "url": original_url,
            "domain": "-",
            "title": "Blocked (SSRF protection)",
            "status": "BLOCKED",
            "success": False
        }

    # 🧠 CACHE CHECK
    cache_key = get_cache_key(original_url)

    if cache_key in cache:
        return cache[cache_key]

    try:

        response = requests.get(
            original_url,
            headers=HEADERS,
            timeout=TIMEOUT,
            allow_redirects=True
        )

        final_url = response.url

        if not is_safe_url(final_url):
            return {
                "url": final_url,
                "domain": "-",
                "title": "Blocked redirect",
                "status": "BLOCKED",
                "success": False
            }

        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        raw_title = (
            soup.title.string
            if soup.title and soup.title.string
            else None
        )

        title = clean_title(raw_title)

        result = {
            "url": final_url,
            "domain": urlparse(final_url).netloc,
            "title": title,
            "status": response.status_code,
            "success": True
        }

        # 🧠 SALVA IN CACHE
        cache[cache_key] = result

        return result

    except Exception as e:

        result = {
            "url": original_url,
            "domain": "-",
            "title": str(e),
            "status": "ERR",
            "success": False
        }

        cache[cache_key] = result

        return result


@app.route("/")
def index():
    return render_template("index.html")

def clean_title(text: str) -> str:

    if not text:
        return "-"

    text = unicodedata.normalize("NFKC", text)

    # sostituisce solo caratteri “sporchi tipici”
    replacements = {
        "â€“": "-",
        "â€”": "-",
        "â€˜": "'",
        "â€™": "'",
        "â€œ": '"',
        "â€": '"'
    }

    for k, v in replacements.items():
        text = text.replace(k, v)

    text = re.sub(r"\s+", " ", text).strip()

    return text or "-"



@app.route("/scan")
@limiter.limit("10 per minute")
def scan():

    urls = load_urls()

    results = []

    with ThreadPoolExecutor(
        max_workers=MAX_THREADS
    ) as executor:

        futures = [
            executor.submit(fetch_title, url)
            for url in urls
        ]

        for future in futures:
            results.append(future.result())

        results.sort(
            key=lambda x: (
                x["status"] != 200,   # prima i 200
                x["domain"].lower()   # poi ordine alfabetico
            )
        )

    return jsonify(results)


if __name__ == "__main__":
    app.run(debug=True)