
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse
import json
import re


ROOT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_FILE = ROOT_DIR / "Backend" / "data" / "comparison_results.json"


def money(value):
    if not value:
        return None

    try:
        return float(value.replace(",", ""))
    except (ValueError, AttributeError):
        return None


def extract_amazon(page):

    content = page.get("page_content", "")

    match = re.search(
        r"Without Exchange\s+([\d,]+(?:\.\d{2})?)\s+([\d,]+(?:\.\d{2})?)",
        content,
        re.IGNORECASE
    )

    if not match:
        return None, None, []

    listed = money(match.group(1))
    mrp = money(match.group(2))

    offers = []

    patterns = [
        (
            r"Upto\s*₹\s*([\d,]+(?:\.\d{2})?)\s+cashback[^\n]*",
            "cashback"
        ),
        (
            r"Upto\s*₹\s*([\d,]+(?:\.\d{2})?)\s+EMI interest savings[^\n]*",
            "no_cost_emi"
        ),
        (
            r"Upto\s*₹\s*([\d,]+(?:\.\d{2})?)\s+discount[^\n]*",
            "instant_discount"
        )
    ]

    for pattern, benefit in patterns:

        for found in re.finditer(pattern, content, re.IGNORECASE):

            offers.append({
                "benefit_type": benefit,
                "amount_inr": money(found.group(1)),
                "conditions": found.group(0).strip(),
                "eligibility": "Requires qualifying payment method"
            })

    return listed, mrp, offers


def extract_flipkart(page):

    content = page.get("page_content", "")

    # Anchor extraction to the selected 256GB product heading.
    marker = "Samsung Galaxy S25 5G Snapdragon (Icyblue, 256 GB) (12 GB RAM)"

    index = content.find(marker)

    if index == -1:
        return None, None, None, []

    section = content[index:index + 2500]

    price_match = re.search(
        r"\b([\d,]+)\s*\n₹([\d,]+)",
        section
    )

    if not price_match:
        return None, None, None, []

    mrp = money(price_match.group(1))
    listed = money(price_match.group(2))

    buy_match = re.search(
        r"Buy at ₹([\d,]+)",
        section,
        re.IGNORECASE
    )

    displayed_offer = (
        money(buy_match.group(1))
        if buy_match else None
    )

    offers = []

    bank_match = re.search(
        r"Bank offers\s*₹([\d,]+)\s+off",
        section,
        re.IGNORECASE
    )

    if bank_match:
        offers.append({
            "benefit_type": "instant_discount",
            "amount_inr": money(bank_match.group(1)),
            "conditions": "Bank offer displayed; issuer and eligibility require verification."
        })

    return listed, mrp, displayed_offer, offers


def find_croma_search_price(search_data, page):

    candidates = (
        search_data.get("retailers", {})
        .get("Croma", {})
        .get("candidates", [])
    )

    product_id = None

    match = re.search(
        r"/p/(\d+)",
        page.get("page_url", "")
    )

    if match:
        product_id = match.group(1)

    for candidate in candidates:

        url = candidate.get("url", "")

        if product_id and f"/p/{product_id}" in url:

            snippet = candidate.get("snippet", "")

            price_match = re.search(
                r"₹\s*([\d,]+(?:\.\d{2})?)",
                snippet
            )

            if price_match:
                return money(price_match.group(1))

    return None


def extract_croma(page, search_data):

    content = page.get("page_content", "")

    # First try actual fetched page content.
    price_match = re.search(
        r"(?:Selling Price|Price)\s*[:\-]?\s*₹\s*([\d,]+(?:\.\d{2})?)",
        content,
        re.IGNORECASE
    )

    if price_match:
        return money(price_match.group(1)), "verified"

    # Search snippet fallback is explicitly labelled provisional.
    snippet_price = find_croma_search_price(search_data, page)

    if snippet_price is not None:
        return snippet_price, "search_snippet_only"

    return None, "needs_review"


def extract_reliance(page):

    content = page.get("page_content", "")

    mrp_match = re.search(
        r"MRP\s*₹\s*([\d,]+(?:\.\d{2})?)",
        content,
        re.IGNORECASE
    )

    mrp = money(mrp_match.group(1)) if mrp_match else None

    # Do not mistake MRP for selling price.
    return None, mrp


def build_price_comparison(product_query, search_data, verification_data):

    retailer_results = []

    pages = {
        page["retailer"]: page
        for page in verification_data.get("results", [])
    }

    for retailer in [
        "Amazon",
        "Flipkart",
        "Croma",
        "Reliance Digital"
    ]:

        page = pages.get(retailer)

        result = {
            "retailer": retailer,
            "listed_price_inr": None,
            "mrp_inr": None,
            "displayed_offer_price_inr": None,
            "offers": [],
            "effective_price_inr": None,
            "price_status": "needs_review",
            "source_url": None,
            "retrieved_at": None
        }

        if not page or page.get("fetch_status") != "retrieved":

            result["price_status"] = "fetch_failed"
            retailer_results.append(result)
            continue

        result["source_url"] = page.get("page_url") or page.get("url")
        result["retrieved_at"] = page.get("retrieved_at")

        if retailer == "Amazon":

            listed, mrp, offers = extract_amazon(page)

            result["listed_price_inr"] = listed
            result["mrp_inr"] = mrp
            result["offers"] = offers

            if listed is not None:
                result["price_status"] = "verified"

        elif retailer == "Flipkart":

            listed, mrp, offer_price, offers = extract_flipkart(page)

            result["listed_price_inr"] = listed
            result["mrp_inr"] = mrp
            result["displayed_offer_price_inr"] = offer_price
            result["offers"] = offers

            if listed is not None:
                result["price_status"] = "verified"

        elif retailer == "Croma":

            listed, status = extract_croma(page, search_data)

            result["listed_price_inr"] = listed
            result["price_status"] = status

        elif retailer == "Reliance Digital":

            listed, mrp = extract_reliance(page)

            result["listed_price_inr"] = listed
            result["mrp_inr"] = mrp
            result["price_status"] = "needs_review"

        retailer_results.append(result)

    verified_prices = [
        item for item in retailer_results
        if item["price_status"] == "verified"
        and item["listed_price_inr"] is not None
    ]

    lowest = min(
        verified_prices,
        key=lambda item: item["listed_price_inr"],
        default=None
    )

    return {
        "product_query": product_query,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "currency": "INR",
        "retailers": retailer_results,
        "lowest_listed_price": (
            lowest["retailer"] if lowest else None
        ),
        "lowest_listed_price_inr": (
            lowest["listed_price_inr"] if lowest else None
        ),
        "effective_price_comparison": "Pending payment eligibility verification"
    }


def save_price_comparison(data):

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT_FILE.write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"\nPrice comparison saved: {OUTPUT_FILE}")
