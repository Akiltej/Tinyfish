
from pathlib import Path
import json
from price_extractor import build_price_comparison, save_price_comparison
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse
from retailer_search import search_all_retailers, save_results
from product_matcher import match_all_retailers, save_matches
from product_verifier import verify_all_candidates, save_verification_results
from dynamic_price_verifier import enhance_price_comparison, save_dynamic_results

app = FastAPI(
    title="Gadget Price Checker",
    description="Live gadget price comparison powered by TinyFish",
    version="1.0.0"
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESULT_FILE = DATA_DIR / "comparison_results.json"
FRONTEND_FILE = BASE_DIR / "index.html"


@app.get("/", include_in_schema=False)
def serve_frontend():
    return FileResponse(FRONTEND_FILE)


class SearchRequest(BaseModel):
    product_query: str = Field(min_length=2, max_length=200)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "Gadget Price Checker"
    }


@app.get("/api/comparison")
def get_comparison():

    if not RESULT_FILE.exists():
        raise HTTPException(
            status_code=404,
            detail="No comparison results available."
        )

    try:
        return json.loads(
            RESULT_FILE.read_text(encoding="utf-8")
        )
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=500,
            detail="Invalid comparison results."
        )


@app.post("/api/search")
def search_products(request: SearchRequest):

    query = request.product_query.strip()

    try:
        # Stage 1: Live retailer search
        search_data = search_all_retailers(query)
        save_results(search_data)

        # Stage 2: Exact variant matching
        matching_data = match_all_retailers(search_data)
        save_matches(matching_data)

        # Stage 3: Fetch exact product pages
        verification_data = verify_all_candidates(matching_data)
        save_verification_results(verification_data)

        price_data = build_price_comparison(
            query,
            search_data,
            verification_data
        )

        # Stage 5: Dynamic price verification
        price_data, dynamic_data = enhance_price_comparison(
            matching_data,
            price_data
        )

        save_dynamic_results(dynamic_data)
        save_price_comparison(price_data)

        save_price_comparison(price_data)

        return {
            "product_query": query,
            "search_results": search_data,
            "matching_results": matching_data,
            "verification_results": verification_data,
            "price_comparison": price_data
        }

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"Comparison pipeline failed: {error}"
        ) from error
