
from pathlib import Path
from urllib.parse import urlparse
import json
import re


ROOT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_FILE = ROOT_DIR / "Backend" / "data" / "matched_candidates.json"

STORAGE_SIZES = {64, 128, 256, 512, 1024, 2048}

COLOURS = {
    "icyblue", "blueblack", "silver", "black", "white",
    "navy", "mint", "green", "blue", "red", "gold",
    "pink", "purple", "grey", "gray", "graphite",
    "coral", "pinkgold", "starlight", "midnight"
}

VARIANT_WORDS = {
    "ultra", "plus", "fe", "edge", "pro", "max", "mini", "lite"
}

STOP_WORDS = {
    "gb", "tb", "ram", "rom", "storage", "memory",
    "internal", "colour", "color", "with", "and",
    "the", "for", "in", "of", "phone"
}


# --------------------------------
# URL helpers
# --------------------------------

def normalise_url(url):
    parsed = urlparse(url or "")
    hostname = (parsed.hostname or "").lower()
    path = parsed.path.rstrip("/").lower()

    return f"{hostname}{path}"


def is_product_page(retailer, url):
    parsed = urlparse(url or "")
    path = parsed.path.lower()

    patterns = {
        "Amazon": r"/dp/[a-z0-9]{10}",
        "Flipkart": r"/p/",
        "Croma": r"/p/\d+",
        "Reliance Digital": r"/product/"
    }

    pattern = patterns.get(retailer)

    return bool(pattern and re.search(pattern, path))


# --------------------------------
# Query parsing
# --------------------------------

def parse_query(query):

    text = query.lower()

    # Explicit RAM, when provided
    ram_match = re.search(
        r"\b(\d{1,2})\s*gb\s*(?:ram|memory)\b",
        text
    )

    # Storage capacity
    storage_match = re.search(
        r"\b(64|128|256|512|1024|2048)\s*gb\b",
        text
    )

    storage = int(storage_match.group(1)) if storage_match else None

    # Handle 1TB / 2TB storage
    if storage is None:
        tb_match = re.search(r"\b(1|2)\s*tb\b", text)
        if tb_match:
            storage = int(tb_match.group(1)) * 1024

    ram = int(ram_match.group(1)) if ram_match else None

    # Also recognise queries like "12GB 256GB"
    if ram is None:
        gb_values = [
            int(value)
            for value in re.findall(r"\b(\d{1,2})\s*gb\b", text)
        ]

        for value in gb_values:
            if value not in STORAGE_SIZES and value <= 64:
                ram = value
                break

    compact = re.sub(r"[^a-z0-9]", "", text)

    colour = next(
        (c for c in sorted(COLOURS, key=len, reverse=True) if c in compact),
        None
    )

    return {
        "ram": ram,
        "storage": storage,
        "colour": colour
    }


# --------------------------------
# Product identity matching
# --------------------------------

def identity_tokens(text):

    text = re.sub(
        r"\b\d{1,4}\s*(?:gb|tb)\b",
        " ",
        text.lower()
    )

    tokens = re.findall(r"[a-z0-9]+", text)

    return {
        token for token in tokens
        if token not in STOP_WORDS
        and token not in COLOURS
    }



def correct_model(title, snippet, query):

    requested = identity_tokens(query)
    observed = identity_tokens(f"{title} {snippet}")

    unexpected_variants = (
        observed & VARIANT_WORDS
    ) - requested

    if unexpected_variants:
        return False, (
            "Different model variant found: "
            + ", ".join(sorted(unexpected_variants))
        )

    missing = requested - observed

    if missing:

        # Missing model numbers indicate a different or unconfirmed model.
        missing_model = {
            token for token in missing
            if re.search(r"\d", token)
        }

        if missing_model:
            return False, (
                "Model identifier mismatch: "
                + ", ".join(sorted(missing_model))
            )

        return None, (
            "Some model identity terms are unconfirmed: "
            + ", ".join(sorted(missing))
        )

    return True, "Product identity sufficiently matches."



# --------------------------------
# Specification extraction
# --------------------------------

def extract_title_specs(title, snippet=""):

    title = title or ""
    snippet = snippet or ""

    ram_match = re.search(
        r"\b(\d{1,2})\s*gb\s*(?:ram|memory)\b",
        title,
        re.IGNORECASE
    )

    if not ram_match:
        ram_match = re.search(
            r"\b(\d{1,2})\s*gb\s*(?:ram|memory)\b",
            snippet,
            re.IGNORECASE
        )

    storage_values = [
        int(value)
        for value in re.findall(
            r"\b(64|128|256|512|1024|2048)\s*gb\b",
            title,
            re.IGNORECASE
        )
    ]

    # Use the snippet only if the title contains no storage value
    if not storage_values:
        storage_values = [
            int(value)
            for value in re.findall(
                r"\b(64|128|256|512|1024|2048)\s*gb\b",
                snippet,
                re.IGNORECASE
            )
        ]

    combined = re.sub(
        r"[^a-z0-9]",
        "",
        f"{title} {snippet}".lower()
    )

    return {
        "ram": int(ram_match.group(1)) if ram_match else None,
        "storage_values": storage_values,
        "colour_text": combined
    }


# --------------------------------
# Candidate matching
# --------------------------------


def match_candidate(candidate, retailer, query, requested):

    title = candidate.get("title") or ""
    snippet = candidate.get("snippet") or ""
    url = candidate.get("url") or ""

    result = {
        **candidate,
        "match_status": "needs_review",
        "match_reasons": [],
        "observed_specs": extract_title_specs(title, snippet)
    }

    # 1. Product page check
    if not is_product_page(retailer, url):
        result["match_status"] = "rejected_non_product_page"
        result["match_reasons"].append(
            "Not a recognised product detail page."
        )
        return result

    # 2. Product identity check
    identity_ok, identity_reason = correct_model(
        title, snippet, query
    )

    if identity_ok is False:
        result["match_status"] = "rejected_different_product"
        result["match_reasons"].append(identity_reason)
        return result

    if identity_ok is None:
        result["match_status"] = "needs_review"
        result["match_reasons"].append(identity_reason)
        return result

    observed = result["observed_specs"]

    # 3. RAM verification
    if requested["ram"] is not None:

        if observed["ram"] is None:
            result["match_status"] = "needs_review"
            result["match_reasons"].append(
                "RAM could not be confirmed."
            )
            return result

        if observed["ram"] != requested["ram"]:
            result["match_status"] = "rejected_variant"
            result["match_reasons"].append("RAM mismatch.")
            return result

    # 4. Storage verification
    if requested["storage"] is not None:

        storage_values = observed["storage_values"]

        if not storage_values:
            result["match_status"] = "needs_review"
            result["match_reasons"].append(
                "Storage could not be confirmed."
            )
            return result

        if requested["storage"] not in storage_values:
            result["match_status"] = "rejected_variant"
            result["match_reasons"].append(
                f"Storage mismatch. Found: {storage_values}"
            )
            return result

    # 5. Colour verification
    if requested["colour"] is not None:

        if requested["colour"] not in observed["colour_text"]:
            result["match_status"] = "needs_review"
            result["match_reasons"].append(
                "Requested colour could not be confirmed."
            )
            return result

    # 6. All checks passed
    result["match_status"] = "candidate_match"
    result["match_reasons"].append(
        "Product identity and requested specifications match."
    )

    return result


    observed = result["observed_specs"]

    # RAM check
    if requested["ram"] is not None:

        if observed["ram"] is None:
            result["match_status"] = "needs_review"
            result["match_reasons"].append(
                "RAM could not be confirmed."
            )
            return result

        if observed["ram"] != requested["ram"]:
            result["match_status"] = "rejected_variant"
            result["match_reasons"].append("RAM mismatch.")
            return result

    # Storage check
    if requested["storage"] is not None:

        values = observed["storage_values"]

        if not values:
            result["match_status"] = "needs_review"
            result["match_reasons"].append(
                "Storage could not be confirmed."
            )
            return result

        if requested["storage"] not in values:
            result["match_status"] = "rejected_variant"
            result["match_reasons"].append(
                f"Storage mismatch. Found: {values}"
            )
            return result

        if len(values) > 1:
            result["match_status"] = "needs_review"
            result["match_reasons"].append(
                "Multiple storage capacities found."
            )
            return result

    # Colour check
    if requested["colour"] is not None:

        if requested["colour"] not in observed["colour_text"]:
            result["match_status"] = "needs_review"
            result["match_reasons"].append(
                "Requested colour could not be confirmed."
            )
            return result

    result["match_status"] = "candidate_match"
    result["match_reasons"].append(
        identity_reason
    )

    return result


# --------------------------------
# Remove duplicate URLs
# --------------------------------


def deduplicate(candidates, retailer):

    seen = set()
    unique = []

    for candidate in candidates:

        url = candidate.get("url", "")
        parsed = urlparse(url)
        path = parsed.path.lower()

        key = None

        if retailer == "Amazon":
            match = re.search(r"/dp/([a-z0-9]{10})", path)
            if match:
                key = match.group(1)

        elif retailer == "Croma":
            match = re.search(r"/p/(\d+)", path)
            if match:
                key = match.group(1)

        elif retailer == "Flipkart":
            match = re.search(r"/p/([a-z0-9]+)", path)
            if match:
                key = match.group(1)

        if key is None:
            key = normalise_url(url)

        if key in seen:
            continue

        seen.add(key)
        unique.append(candidate)

    return unique



# --------------------------------
# Match all retailers
# --------------------------------

def match_all_retailers(data):

    query = data["product_query"]
    requested = parse_query(query)

    output = {
        "product_query": query,
        "requested_specs": requested,
        "retailers": {}
    }

    for retailer, retailer_data in data["retailers"].items():

        print(f"\nMatching {retailer}...")

        candidates = deduplicate(
            retailer_data.get("candidates", []),
            retailer
        )

        processed = []

        for candidate in candidates:

            result = match_candidate(
                candidate,
                retailer,
                query,
                requested
            )

            processed.append(result)

            print(
                result["match_status"],
                result.get("title")
            )

        output["retailers"][retailer] = {
            "search_status": retailer_data.get("status"),
            "candidate_count": len(processed),
            "matched_count": sum(
                item["match_status"] == "candidate_match"
                for item in processed
            ),
            "candidates": processed
        }

    return output


# --------------------------------
# Save matching results
# --------------------------------

def save_matches(data):

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT_FILE.write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"\nMatched results saved to: {OUTPUT_FILE}")


# --------------------------------
# Standalone testing
# --------------------------------

def main():

    input_file = ROOT_DIR / "Backend" / "data" / "discovered_products.json"

    if not input_file.exists():
        raise FileNotFoundError(
            f"Search results not found: {input_file}"
        )

    data = json.loads(
        input_file.read_text(encoding="utf-8")
    )

    matched = match_all_retailers(data)
    save_matches(matched)


if __name__ == "__main__":
    main()
