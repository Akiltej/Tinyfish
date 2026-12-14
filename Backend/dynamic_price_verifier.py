
from pathlib import Path
from datetime import datetime, timezone
import os
import json

from dotenv import load_dotenv
from tinyfish import TinyFish, RunStatus


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "Backend" / "data"

load_dotenv(ROOT / ".env", override=True)

api_key = os.getenv("TINYFISH_API_KEY")

if not api_key:
    raise RuntimeError("TinyFish API key not found!")

client = TinyFish(api_key=api_key)


OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "retailer": {"type": "string"},
        "product_title": {"type": "string", "nullable": True},
        "listed_price_inr": {"type": "number", "nullable": True},
        "mrp_inr": {"type": "number", "nullable": True},
        "seller": {"type": "string", "nullable": True},
        "availability": {"type": "string", "nullable": True},
        "delivery_estimate": {"type": "string", "nullable": True},
        "pincode_required": {"type": "boolean"},
        "offers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "offer_name": {"type": "string"},
                    "benefit_type": {"type": "string"},
                    "amount_inr": {"type": "number", "nullable": True},
                    "conditions": {"type": "string", "nullable": True}
                },
                "required": [
                    "offer_name",
                    "benefit_type",
                    "amount_inr",
                    "conditions"
                ]
            }
        },
        "price_status": {
            "type": "string",
            "enum": [
                "verified",
                "price_not_visible",
                "pincode_required",
                "blocked",
                "unverified"
            ]
        },
        "evidence": {
            "type": "array",
            "items": {"type": "string"}
        }
    },
    "required": [
        "retailer",
        "product_title",
        "listed_price_inr",
        "mrp_inr",
        "seller",
        "availability",
        "delivery_estimate",
        "pincode_required",
        "offers",
        "price_status",
        "evidence"
    ]
}


def verify_retailer(retailer, product_query, url):

    print(f"\nStarting TinyAgent for {retailer}...")
    print("Product:", product_query)

    goal = f"""
    Inspect this exact product listing using a read-only browser session.

    Product requested: {product_query}
    Retailer: {retailer}

    Tasks:

    1. Open the supplied product URL and wait for dynamic content.
    2. Confirm that the displayed product matches the requested model
       and all specified variants.
    3. Extract the regular listed selling price and MRP separately.
    4. Never treat MRP as the selling price.
    5. Extract seller and availability if visible.
    6. Extract delivery information if visible.
    7. Inspect displayed bank offers and their full conditions.
    8. Keep instant discounts, cashback and EMI separate.
    9. Do not calculate effective price without confirmed eligibility.
    10. Do not invent or assume a delivery pincode.
    11. If price is unavailable, return null.
    12. Include evidence supporting the extracted price.
    13. If the page is for a different variant, do not report its price
        as belonging to the requested product.

    Safety:
    - Read-only browsing.
    - Do not log in.
    - Do not add to cart.
    - Do not purchase anything.
    - Do not bypass CAPTCHA or access controls.

    Return only facts supported by the page.
    """

    response = client.agent.run(
        goal=goal,
        url=url,
        output_schema=OUTPUT_SCHEMA
    )

    if response.status == RunStatus.COMPLETED:

        result = response.result

        if isinstance(result, str):
            result = json.loads(result)

        return result

    error = (
        response.error.message
        if response.error
        else str(response.status)
    )

    return {
        "retailer": retailer,
        "price_status": "unverified",
        "error": error
    }


def enhance_price_comparison(matching_data, price_data):

    agent_results = []

    for price_item in price_data.get("retailers", []):

        retailer = price_item["retailer"]

        # Skip retailers whose page price is already verified.
        if (
            price_item.get("price_status") == "verified"
            and price_item.get("listed_price_inr") is not None
        ):
            continue

        retailer_data = matching_data.get(
            "retailers", {}
        ).get(retailer, {})

        candidates = retailer_data.get("candidates", [])

        candidate = next(
            (
                item for item in candidates
                if item.get("match_status") == "candidate_match"
            ),
            None
        )

        if not candidate:
            print(f"\n{retailer}: No exact-match candidate for TinyAgent.")
            continue

        try:

            result = verify_retailer(
                retailer,
                matching_data["product_query"],
                candidate["url"]
            )

        except Exception as error:

            result = {
                "retailer": retailer,
                "price_status": "unverified",
                "error": str(error)
            }

        result["source_url"] = candidate["url"]
        result["retrieved_at"] = datetime.now(
            timezone.utc
        ).isoformat()

        agent_results.append(result)

        # Update only using structured Agent evidence.
        agent_price = result.get("listed_price_inr")
        agent_status = result.get("price_status")

        if (
            agent_status == "verified"
            and agent_price is not None
        ):
            price_item["listed_price_inr"] = agent_price
            price_item["price_status"] = "verified"

        elif agent_price is not None:
            # A visible but conditional or location-dependent price
            # is not automatically a verified listed price.
            price_item["listed_price_inr"] = agent_price
            price_item["price_status"] = agent_status or "unverified"

        elif price_item.get("price_status") != "search_snippet_only":
            price_item["price_status"] = agent_status or "unverified"

        if result.get("mrp_inr") is not None:
            price_item["mrp_inr"] = result["mrp_inr"]

        if result.get("seller"):
            price_item["seller"] = result["seller"]

        if result.get("availability"):
            price_item["availability"] = result["availability"]

        if result.get("delivery_estimate"):
            price_item["delivery_estimate"] = result["delivery_estimate"]

        price_item["pincode_required"] = result.get(
            "pincode_required", False
        )

        # Preserve previously extracted offers if Agent finds none.
        if result.get("offers"):
            price_item["offers"] = result["offers"]

        price_item["evidence"] = result.get("evidence", [])

    # Recalculate lowest page-verified selling price.
    verified = [
        item for item in price_data["retailers"]
        if item.get("price_status") == "verified"
        and item.get("listed_price_inr") is not None
    ]

    lowest = min(
        verified,
        key=lambda item: item["listed_price_inr"],
        default=None
    )

    price_data["lowest_listed_price"] = (
        lowest["retailer"] if lowest else None
    )

    price_data["lowest_listed_price_inr"] = (
        lowest["listed_price_inr"] if lowest else None
    )

    price_data["effective_price_comparison"] = (
        "Pending payment eligibility verification"
    )

    dynamic_data = {
        "product_query": matching_data["product_query"],
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "results": agent_results
    }

    return price_data, dynamic_data


def save_dynamic_results(data):

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    output_file = DATA_DIR / "dynamic_price_results.json"

    output_file.write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\nDynamic verification saved:", output_file)
