from pathlib import Path
import json

file_path = Path(__file__).resolve().parent / "data" / "verification_pages.json"

if not file_path.exists():
    print("ERROR: verification_pages.json not found")
    raise SystemExit(1)

data = json.loads(file_path.read_text(encoding="utf-8"))

print("PRODUCT:", data.get("product_query"))

for item in data.get("results", []):

    print("\n" + "=" * 50)
    print("RETAILER:", item.get("retailer"))
    print("FETCH STATUS:", item.get("fetch_status"))
    print("URL:", item.get("url"))
    print("ERRORS:", item.get("errors"))
    print("PAGE TITLE:", item.get("page_title"))

    content = item.get("page_content") or ""

    print("\nPRICE-RELATED LINES:")

    count = 0

    for line in content.splitlines():
        if any(word in line.lower() for word in ["₹", "price", "mrp"]):
            print(line.strip())
            count += 1

            if count >= 15:
                break

    if count == 0:
        print("No price-related lines found.")