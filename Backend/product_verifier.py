
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse
import json
import os
import re

from dotenv import load_dotenv
from tinyfish import TinyFish


ROOT_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = ROOT_DIR / "Backend" / "data" / "matched_candidates.json"
OUTPUT_FILE = ROOT_DIR / "Backend" / "data" / "verification_pages.json"

load_dotenv(ROOT_DIR / ".env", override=True)

api_key = os.getenv("TINYFISH_API_KEY")

if not api_key:
    raise RuntimeError("TinyFish API key not found!")

client = TinyFish(api_key=api_key)


# --------------------------------
# Canonical product identification
# --------------------------------

def canonical_key(retailer, url):

    parsed = urlparse(url)
    path = parsed.path

    if retailer == "Amazon":
        match = re.search(r"/dp/([A-Z0-9]{10})", path, re.I)
        if match:
            return f"amazon:{match.group(1).upper()}"

    elif retailer == "Croma":
        match = re.search(r"/p/(\d+)", path)
        if match:
            return f"croma:{match.group(1)}"

    elif retailer == "Flipkart":
        match = re.search(r"/p/([^/]+)", path)
        if match:
            return f"flipkart:{match.group(1).lower()}"

    elif retailer == "Reliance Digital":
        return f"reliance:{path.rstrip('/').split('/')[-1].lower()}"

    return f"{retailer}:{parsed.hostname}:{path.lower()}"


# --------------------------------
# Collect exact-match candidates
# --------------------------------

def get_shortlist(data):

    shortlist = []

    for retailer, retailer_data in data["retailers"].items():

        seen = set()
        retailer_count = 0

        for candidate in retailer_data.get("candidates", []):

            # Never fetch uncertain or rejected variants
            if candidate.get("match_status") != "candidate_match":
                continue

            url = candidate.get("url")

            if not url:
                continue

            key = canonical_key(retailer, url)

            if key in seen:
                continue

            seen.add(key)

            shortlist.append({
                "retailer": retailer,
                "title": candidate.get("title"),
                "url": url,
                "product_key": key,
                "previous_match_status": "candidate_match"
            })

            retailer_count += 1

            # Limit TinyFish usage
            if retailer_count >= 1:
                break

    return shortlist


# --------------------------------
# Fetch actual product page
# --------------------------------

def fetch_candidate(candidate):

    print(
        f"\nFetching {candidate['retailer']}: "
        f"{candidate['title']}"
    )

    try:

        response = client.fetch.get_contents(
            urls=[candidate["url"]],
            format="markdown",
            per_url_timeout_ms=45000
        )

        if not response.results:

            return {
                **candidate,
                "fetch_status": "failed",
                "errors": response.errors,
                "retrieved_at": datetime.now(
                    timezone.utc
                ).isoformat()
            }

        page = response.results[0]

        return {
            **candidate,
            "fetch_status": "retrieved",
            "page_title": page.title,
            "page_url": page.url,
            "page_content": (page.text or "")[:12000],
            "errors": response.errors,
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat()
        }

    except Exception as error:

        return {
            **candidate,
            "fetch_status": "failed",
            "errors": [str(error)],
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat()
        }


# --------------------------------
# Verify all shortlisted products
# --------------------------------

def verify_all_candidates(data):

    shortlist = get_shortlist(data)

    print(f"\nShortlisted {len(shortlist)} exact-match pages.")

    results = []

    for candidate in shortlist:

        result = fetch_candidate(candidate)
        results.append(result)

        print("Fetch status:", result["fetch_status"])

        if result["fetch_status"] == "retrieved":
            print("Page title:", result.get("page_title"))
            print("Page URL:", result.get("page_url"))

    retailer_summary = {}

    for retailer in data["retailers"]:

        retailer_results = [
            item for item in results
            if item["retailer"] == retailer
        ]

        retailer_summary[retailer] = {
            "pages_attempted": len(retailer_results),
            "pages_retrieved": sum(
                item["fetch_status"] == "retrieved"
                for item in retailer_results
            ),
            "pages_failed": sum(
                item["fetch_status"] == "failed"
                for item in retailer_results
            )
        }

    return {
        "product_query": data["product_query"],
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "retailer_summary": retailer_summary,
        "results": results
    }


# --------------------------------
# Save results
# --------------------------------

def save_verification_results(data):

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT_FILE.write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"\nVerification results saved to: {OUTPUT_FILE}")


# --------------------------------
# Standalone testing
# --------------------------------

def main():

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Missing matcher output: {INPUT_FILE}"
        )

    data = json.loads(
        INPUT_FILE.read_text(encoding="utf-8")
    )

    results = verify_all_candidates(data)
    save_verification_results(results)

    print("\nVerification completed.")
    print(json.dumps(
        results["retailer_summary"],
        indent=4
    ))


if __name__ == "__main__":
    main()
