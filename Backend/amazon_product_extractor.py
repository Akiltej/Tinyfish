
from pathlib import Path
from datetime import datetime, timezone
import os
import re
from urllib.parse import urlparse

from dotenv import load_dotenv
from tinyfish import TinyFish

from schemas import RetailerProduct, ProductVariant


# --------------------------------
# Configuration
# --------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env", override=True)

api_key = os.getenv("TINYFISH_API_KEY")

if not api_key:
    raise RuntimeError("TinyFish API key not found!")

client = TinyFish(api_key=api_key)




# --------------------------------
# Extraction helpers
# --------------------------------

def extract_price(pattern, text):
    match = re.search(pattern, text, re.IGNORECASE)

    if match:
        return float(match.group(1).replace(",", ""))

    return None


def extract_product_data(title, url, text):

    # Extract listed price
    listed_price = extract_price(
        r"Without Exchange\s+₹?\s*([\d,]+(?:\.\d{1,2})?)",
        text
    )

    # Fallback price pattern
    if listed_price is None:
        listed_price = extract_price(
            r"₹([\d,]+(?:\.\d{1,2})?)\s+with\s+\d+\s+percent\s+savings",
            text
        )

    # Extract MRP
    mrp = extract_price(
        r"M\.R\.P\.?\s*:\s*₹?\s*([\d,]+(?:\.\d{1,2})?)",
        text
    )

    # Calculate discount
    discount_percentage = None

    if listed_price is not None and mrp and mrp > 0:
        discount_percentage = round(
            ((mrp - listed_price) / mrp) * 100,
            2
        )

    # Extract product variant
    variant_match = re.search(
        r"\(([^(),]+),\s*(\d+)\s*GB\s*RAM,\s*(\d+)\s*GB\s*Storage\)",
        title,
        re.IGNORECASE
    )

    variant = None

    if variant_match:
        variant = ProductVariant(
            colour=variant_match.group(1).strip(),
            ram=int(variant_match.group(2)),
            storage=int(variant_match.group(3))
        )

    # Extract offers section
    offers_match = re.search(
        r"##### Offers(.*?)(?:\*Next page\*|\Z)",
        text,
        re.IGNORECASE | re.DOTALL
    )

    offers_raw = (
        offers_match.group(1).strip()
        if offers_match
        else None
    )

    # Validate using Pydantic
    product = RetailerProduct(
        retailer="Amazon",
        product_title=title,
        variant=variant,
        listed_price=listed_price,
        mrp=mrp,
        discount_percentage=discount_percentage,
        seller=None,
        availability=None,
        delivery_estimate=None,
        offers_raw=offers_raw,
        effective_price=None,
        product_url=url,
        retrieved_at=datetime.now(timezone.utc),
        status="retrieved"
    )

    return product


# --------------------------------
# Save structured JSON
# --------------------------------

def save_product(product):

    output_directory = PROJECT_ROOT / "Backend" / "data"

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = output_directory / "amazon_product.json"

    output_file.write_text(
        product.model_dump_json(indent=4),
        encoding="utf-8"
    )

    print(f"\nProduct saved to: {output_file}")


# --------------------------------
# Main execution
# --------------------------------


def main():

    product_url = input(
        "Enter an Amazon India product URL: "
    ).strip()

    # Validate URL
    parsed_url = urlparse(product_url)

    if parsed_url.hostname not in {
        "amazon.in",
        "www.amazon.in"
    }:
        raise ValueError("Please enter a valid Amazon India URL.")

    # Extract Amazon product identifier
    asin_match = re.search(
        r"/dp/([A-Z0-9]{10})",
        parsed_url.path,
        re.IGNORECASE
    )

    if not asin_match:
        raise ValueError("Could not identify the Amazon product ID.")

    asin = asin_match.group(1).upper()

    print(f"\nFetching Amazon product: {asin}")

    response = client.fetch.get_contents(
        urls=[product_url],
        format="markdown",
        per_url_timeout_ms=45000
    )

    if response.errors:
        print("Fetch errors:", response.errors)

    if not response.results:
        raise RuntimeError("No product page was retrieved.")

    for page in response.results:

        product = extract_product_data(
            page.title,
            page.url,
            page.text or ""
        )

        print("\nVALIDATED PRODUCT DATA\n")
        print(product.model_dump_json(indent=4))

        output_directory = PROJECT_ROOT / "Backend" / "data"
        output_directory.mkdir(parents=True, exist_ok=True)

        output_file = output_directory / f"amazon_{asin}.json"

        output_file.write_text(
            product.model_dump_json(indent=4),
            encoding="utf-8"
        )

        print(f"\nSaved to: {output_file}")


if __name__ == "__main__":
    main()

