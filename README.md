# Tinyfish
# GadgetIQ – Smart Gadget Price Checker

**Compare gadget prices across multiple Indian retailers using live web data and AI-powered verification.**

GadgetIQ is a web-based price comparison application built using FastAPI and TinyFish. It searches for products across popular Indian e-commerce platforms, identifies matching product variants, verifies pricing information, and presents the results in a unified comparison dashboard.

## Features

- **Multi-Retailer Search:** Searches Amazon India, Flipkart, Croma, and Reliance Digital.
- **Product Matching:** Identifies matching products based on specifications such as RAM, storage, and colour.
- **Live Price Verification:** Uses TinyFish to retrieve information from retailer product pages.
- **Dynamic Price Verification:** Uses an additional verification stage to improve price extraction when standard extraction is insufficient.
- **Offer Comparison:** Displays available discounts, bank offers, and conditional effective prices where detected.
- **Price Transparency:** Separates listed prices, MRP, and conditional offers.
- **Source Links:** Provides links to retailer product pages.
- **Responsive Interface:** Provides a modern dashboard for viewing and comparing results.

## Supported Retailers

| Retailer | Platform |
|---|---|
| Amazon India | amazon.in |
| Flipkart | flipkart.com |
| Croma | croma.com |
| Reliance Digital | reliancedigital.in |

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend development |
| FastAPI | REST API and application server |
| TinyFish | Web search, page fetching, and dynamic verification |
| Pydantic | Request validation and data modelling |
| HTML, CSS, JavaScript | Frontend development |
| Uvicorn | ASGI server |

## Application Architecture

The application follows a multi-stage price comparison pipeline:

1. **Product Search:** Searches supported retailers for the requested gadget.
2. **Product Matching:** Filters results to identify the correct product variant.
3. **Page Verification:** Fetches product pages to retrieve pricing and availability information.
4. **Price Extraction:** Extracts listed prices, MRP, and offer information.
5. **Dynamic Verification:** Uses TinyFish-powered verification to improve incomplete or uncertain results.
6. **Comparison:** Organises the verified information into a unified retailer comparison.
7. **Frontend Display:** Presents the comparison through the GadgetIQ dashboard.

## Project Structure

```text
Tinyfish/
│
├── Backend/
│   ├── main.py
│   ├── index.html
│   ├── schemas.py
│   ├── retailer_search.py
│   ├── product_matcher.py
│   ├── product_verifier.py
│   ├── price_extractor.py
│   ├── price_engine.py
│   ├── dynamic_price_verifier.py
│   └── data/
│
├── .env
├── .gitignore
└── README.md
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Akiltej/Tinyfish.git
cd Tinyfish
```

### 2. Create a Virtual Environment

```bash
python -m venv Backend/.venv
```

Activate it on Windows:

```powershell
.\Backend\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

Install the required Python packages:

```bash
pip install fastapi uvicorn pydantic python-dotenv tinyfish
```

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
TINYFISH_API_KEY=your_tinyfish_api_key
```

Replace the placeholder with your own TinyFish API key.

**Important:** Never commit your `.env` file or expose your API key publicly.

### 5. Start the Application

From the project root, run:

```powershell
.\Backend\.venv\Scripts\python.exe -m uvicorn main:app --app-dir .\Backend --reload
```

### 6. Open GadgetIQ

Visit:

```text
http://127.0.0.1:8000
```

The API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Serves the GadgetIQ frontend |
| GET | `/api/health` | Checks application health |
| GET | `/api/comparison` | Retrieves comparison results |
| POST | `/api/search` | Searches and compares a gadget |

### Example Search Request

**POST** `/api/search`

```json
{
  "product_query": "Samsung Galaxy S25 12GB RAM 256GB"
}
```

## Price Transparency

GadgetIQ distinguishes between:

- **Listed Price:** The price displayed by the retailer.
- **MRP:** The maximum retail price, when available.
- **Conditional Offers:** Discounts that depend on payment methods or eligibility.
- **Effective Price:** A calculated price after applicable offers, where sufficient evidence is available.

Results may be marked for review when a retailer does not provide sufficient evidence. Prices and offers can change depending on availability, location, seller, and promotional conditions.

## Future Improvements

- Historical price tracking and price trends.
- Price drop alerts.
- Improved product variant recognition.
- More retailer integrations.
- Product recommendation system.
- Advanced filtering and sorting options.

## Built With

**GadgetIQ** was developed as part of the TinyFish × GDG Build Day.

The project explores how AI-powered web agents can simplify online price discovery and make gadget shopping more transparent.

---

*GadgetIQ — Find the best price. Shop smarter.*
