
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = ROOT / "Backend" / "data" / "verification_pages.json"

data = json.loads(
    INPUT_FILE.read_text(encoding="utf-8")
)

pattern = re.compile(
    r"₹|mrp|seller|availability|notify me|"
    r"delivery|offer|stock|in stock|out of stock|"
    r"lowest price|buy at",
    re.IGNORECASE
)

for index, page in enumerate(data.get("results", []), start=1):

    print("\n" + "=" * 65)
    print(f"PAGE {index}: {page.get('retailer')}")
    print("TITLE:", page.get("page_title"))
    print("URL:", page.get("page_url"))
    print("FETCH STATUS:", page.get("fetch_status"))
    print("-" * 65)

    content = page.get("page_content") or ""

    matches = [
        line.strip()
        for line in content.splitlines()
        if pattern.search(line)
    ]

    if not matches:
        print("No relevant price or availability information found.")
        continue

    for line in matches[:35]:
        print(line)

print("\nInspection completed.")
