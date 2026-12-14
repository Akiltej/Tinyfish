
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse
import os
import json

from dotenv import load_dotenv
from tinyfish import TinyFish


# Configuration
ROOT_DIR = Path(__file__).resolve().parent.parent

load_dotenv(ROOT_DIR / ".env", override=True)

api_key = os.getenv("TINYFISH_API_KEY")

if not api_key:
    raise RuntimeError("TinyFish API key not found!")

client = TinyFish(api_key=api_key)


RETAILERS = {
    "Amazon": "amazon.in",
    "Flipkart": "flipkart.com",
    "Croma": "croma.com",
    "Reliance Digital": "reliancedigital.in"
}


def belongs_to_retailer(url, domain):
    if not url:
        return False

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    hostname = urlparse(url).hostname

    if not hostname:
        return False

    hostname = hostname.lower()

    return hostname == domain or hostname.endswith("." + domain)


def search_retailer(product_query, retailer, domain):
    search_query = f"site:{domain} {product_query}"

    print(f"\nSearching {retailer}...")
    print(f"Query: {search_query}")

    response = client.search.query(
        search_query,
        location="IN",
        language="en"
    )

    candidates = []

    for result in response.results:
        if not belongs_to_retailer(result.url, domain):
            continue

        candidates.append({
            "retailer": retailer,
            "title": result.title,
            "url": result.url,
            "snippet": result.snippet,
            "verified": False
        })

        if len(candidates) == 5:
            break

    return {
        "status": "ok" if candidates else "no_matching_results",
        "total_search_results": response.total_results,
        "candidates": candidates
    }


def search_all_retailers(product_query):
    output = {
        "product_query": product_query,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "retailers": {}
    }

    for retailer, domain in RETAILERS.items():
        try:
            output["retailers"][retailer] = search_retailer(
                product_query,
                retailer,
                domain
            )

        except Exception as error:
            print(f"\n{retailer} search failed: {error}")

            output["retailers"][retailer] = {
                "status": "failed",
                "error": str(error),
                "candidates": []
            }

    return output


def save_results(data):
    output_dir = ROOT_DIR / "Backend" / "data"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / "discovered_products.json"

    output_file.write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"\nResults saved to: {output_file}")


def main():
    product_query = input(
        "Enter the gadget you want to compare: "
    ).strip()

    if not product_query:
        raise ValueError("Product query cannot be empty.")

    results = search_all_retailers(product_query)

    print("\n========== SEARCH RESULTS ==========\n")

    for retailer, data in results["retailers"].items():
        print(f"\n{retailer}: {data['status']}")

        for candidate in data["candidates"]:
            print("Title:", candidate["title"])
            print("URL:", candidate["url"])

    save_results(results)


if __name__ == "__main__":
    main()
