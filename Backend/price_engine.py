
from pathlib import Path
from datetime import datetime, timezone
import json
import re


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "Backend" / "data"


def load_json(filename):

    path = DATA / filename

    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    return json.loads(path.read_text(encoding="utf-8"))


def money_to_float(value):

    if value is None:
        return None

    if isinstance(value, (int, float)):
        return float(value)

    match = re.search(r"[\d,]+(?:\.\d{1,2})?", str(value))

    if not match:
        return None

    return float(match.group().replace(",", ""))


# ---------------------------------
# Amazon
# ---------------------------------

def process_amazon():

    data = load_json("amazon_B0H2J3PRKV.json")

    offers_raw = data.get("offers_raw") or ""

    offers = []

    for line in offers_raw.splitlines():

        line = line.strip()

        if not line:
            continue

        amount = money_to_float(line)

        if "cashback" in line.lower():

            offers.append({
                "offer_name": "Amazon Pay ICICI Cashback",
                "benefit_type": "cashback",
                "amount_inr": amount,
                "conditions": line,
                "eligible": None
            })

        elif "emi interest savings" in line.lower():

            offers.append({
                "offer_name": "Amazon No Cost EMI",
                "benefit_type": "no_cost_emi",
                "amount_inr": amount,
                "conditions": line,
                "eligible": None
            })

        elif "axis bank" in line.lower():

            offers.append({
                "offer_name": "Axis Bank Credit Card",
                "benefit_type": "instant_discount",
                "amount_inr": amount,
                "conditions": line,
                "eligible": None
            })

    return {
        "retailer": "Amazon",
        "listed_price_inr": data.get("listed_price"),
        "mrp_inr": data.get("mrp"),
        "seller": data.get("seller"),
        "availability": data.get("availability"),
        "variant": data.get("variant"),
        "offers": offers,
        "effective_price_inr": None,
        "price_status": "verified",
        "source_url": data.get("product_url"),
        "retrieved_at": data.get("retrieved_at"),
        "notes": []
    }


# ---------------------------------
# Flipkart
# ---------------------------------

def process_flipkart():

    data = load_json("verification_pages_full.json")

    page = next(
        (
            item for item in data["results"]
            if item.get("retailer") == "Flipkart"
        ),
        None
    )

    if not page:
        raise ValueError("Flipkart page not found")

    text = page.get("page_content") or ""

    # Locate the selected product's price section
    marker = re.search(
        r"Samsung Galaxy S25 5G Snapdragon "
        r"\(Icyblue,\s*256 GB\)\s*\(12 GB RAM\)",
        text,
        re.IGNORECASE
    )

    if not marker:
        return {
            "retailer": "Flipkart",
            "price_status": "unverified",
            "listed_price_inr": None,
            "notes": ["Selected product price section not found."]
        }

    context = text[marker.end():marker.end() + 1200]

    # First listed price after the selected product heading
    price_match = re.search(
        r"₹\s*([\d,]+(?:\.\d{1,2})?)",
        context
    )

    listed_price = (
        money_to_float(price_match.group(1))
        if price_match else None
    )

    # Separate offer-adjusted display price
    offer_match = re.search(
        r"Buy at\s*₹\s*([\d,]+(?:\.\d{1,2})?)",
        context,
        re.IGNORECASE
    )

    offer_price = (
        money_to_float(offer_match.group(1))
        if offer_match else None
    )

    seller_match = re.search(
        r"Seller:\s*([^\n]+)",
        text,
        re.IGNORECASE
    )

    return {
        "retailer": "Flipkart",
        "listed_price_inr": listed_price,
        "mrp_inr": None,
        "seller": seller_match.group(1).strip() if seller_match else None,
        "availability": "unverified",
        "variant": {
            "colour": "Icyblue",
            "ram": 12,
            "storage": 256
        },
        "offers": [],
        "displayed_offer_price_inr": offer_price,
        "effective_price_inr": None,
        "price_status": (
            "verified" if listed_price is not None else "unverified"
        ),
        "source_url": page.get("page_url"),
        "retrieved_at": page.get("retrieved_at"),
        "notes": [
            "Buy-at price is not treated as an unconditional discount."
        ]
    }


# ---------------------------------
# Croma and Reliance
# ---------------------------------

def process_dynamic_retailer(retailer, dynamic_results):

    result = next(
        (
            item for item in dynamic_results
            if item.get("retailer") == retailer
        ),
        None
    )

    if not result:
        raise ValueError(f"{retailer} result not found")

    evidence = " ".join(result.get("evidence", []))

    listed_price = result.get("listed_price_inr")
    mrp = result.get("mrp_inr")

    notes = []

    status = result.get("price_status", "unverified")

    if retailer == "Reliance Digital":

        # Evidence describes this amount as MRP.
        if "MRP label" in evidence:
            listed_price = None
            status = "needs_review"

            notes.append(
                "₹84,999 is identified as MRP; "
                "a separate listed price has not been established."
            )

    return {
        "retailer": retailer,
        "listed_price_inr": listed_price,
        "mrp_inr": mrp,
        "seller": result.get("seller"),
        "availability": result.get("availability"),
        "variant": None,
        "offers": result.get("offers", []),
        "effective_price_inr": None,
        "price_status": status,
        "source_url": None,
        "retrieved_at": result.get("retrieved_at"),
        "delivery_estimate": result.get("delivery_estimate"),
        "pincode_required": result.get("pincode_required"),
        "evidence": result.get("evidence", []),
        "notes": notes
    }


# ---------------------------------
# Build comparison
# ---------------------------------

def main():

    print("Loading retailer data...")

    dynamic = load_json("dynamic_price_results.json")

    retailers = [
        process_amazon(),
        process_flipkart(),
        process_dynamic_retailer("Croma", dynamic),
        process_dynamic_retailer("Reliance Digital", dynamic)
    ]

    # Only rank verified, non-null listed prices
    comparable = [
        item for item in retailers
        if item.get("price_status") == "verified"
        and item.get("listed_price_inr") is not None
    ]

    comparable.sort(
        key=lambda item: item["listed_price_inr"]
    )

    output = {
        "product_query": "Samsung Galaxy S25 12GB 256GB Icyblue",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "currency": "INR",
        "retailers": retailers,
        "lowest_listed_price": (
            comparable[0]["retailer"] if comparable else None
        ),
        "lowest_listed_price_inr": (
            comparable[0]["listed_price_inr"] if comparable else None
        ),
        "effective_price_comparison": "Pending card eligibility verification"
    }

    output_file = DATA / "comparison_results.json"

    output_file.write_text(
        json.dumps(output, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\n========== PRICE COMPARISON ==========")

    for item in retailers:

        price = item.get("listed_price_inr")

        print(
            f"{item['retailer']}: "
            f"{'₹' + format(price, ',.2f') if price is not None else 'Not verified'}"
        )

        print("Status:", item["price_status"])

    print("\nLowest verified listed price:")

    if comparable:
        print(
            comparable[0]["retailer"],
            f"₹{comparable[0]['listed_price_inr']:,.2f}"
        )

    print("\nSaved:", output_file)


if __name__ == "__main__":
    main()
