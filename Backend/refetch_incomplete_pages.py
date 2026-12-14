
from pathlib import Path
from datetime import datetime, timezone
import os
import json

from dotenv import load_dotenv
from tinyfish import TinyFish


ROOT = Path(__file__).resolve().parent.parent

load_dotenv(ROOT / ".env", override=True)

api_key = os.getenv("TINYFISH_API_KEY")

if not api_key:
    raise RuntimeError("TinyFish API key not found!")

client = TinyFish(api_key=api_key)


# Only pages requiring further price inspection
TARGETS = {
    "Flipkart": (
        "https://www.flipkart.com/"
        "samsung-galaxy-s25-5g-snapdragon-icyblue-256-gb/"
        "p/itmb4ce5781b8a3b"
    ),
    "Croma": (
        "https://www.croma.com/"
        "samsung-galaxy-s25-5g-12gb-ram-256gb-icyblue-/"
        "p/313341"
    ),
    "Reliance Digital": (
        "https://reliancedigital.in/"
        "product/samsung-galaxy-s25-5g-256-gb-12-gb-ram-"
        "blue-mobile-phone-m69df8-8850621"
    )
}


def main():

    urls = list(TARGETS.values())

    print("Fetching complete product pages...")

    response = client.fetch.get_contents(
        urls=urls,
        format="markdown",
        per_url_timeout_ms=45000
    )

    results = []

    for page in response.results:

        retailer = next(
            (
                name for name, url in TARGETS.items()
                if url.split("?")[0] in page.url.split("?")[0]
            ),
            "Unknown"
        )

        content = page.text or ""

        results.append({
            "retailer": retailer,
            "page_title": page.title,
            "page_url": page.url,
            "fetch_status": "retrieved",
            "page_content": content,
            "content_length": len(content),
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat()
        })

        print(f"\n{retailer}")
        print("Title:", page.title)
        print("Characters retrieved:", len(content))

        for line in content.splitlines():

            if any(
                term in line.lower()
                for term in [
                    "₹", "mrp", "bank offer",
                    "seller", "notify me",
                    "lowest price", "price:"
                ]
            ):
                print(line.strip())

    output = {
        "product_query": "Samsung Galaxy S25 12GB RAM 256GB Icyblue",
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "errors": response.errors,
        "results": results
    }

    output_file = ROOT / "Backend" / "data" / "verification_pages_full.json"

    output_file.write_text(
        json.dumps(output, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\nComplete pages saved to:")
    print(output_file)


if __name__ == "__main__":
    main()
