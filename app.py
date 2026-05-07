from flask import Flask, render_template, jsonify
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from urllib.parse import urlparse
import re
import unicodedata
import requests

app = Flask(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

TIMEOUT = 10
MAX_THREADS = 10
URLS_FILE = "urls.txt"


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

    try:

        response = requests.get(
            original_url,
            headers=HEADERS,
            timeout=TIMEOUT,
            allow_redirects=True
        )

        response.raise_for_status()

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        raw_title = (
            soup.title.string
            if soup.title and soup.title.string
            else None
        )

        title = clean_title(raw_title)

        return {
            "url": response.url,
            "domain": urlparse(response.url).netloc,
            "title": title,
            "status": response.status_code,
            "success": True
        }

    except Exception as e:

        return {
            "url": original_url,
            "domain": "-",
            "title": str(e),
            "status": "ERR",
            "success": False
        }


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