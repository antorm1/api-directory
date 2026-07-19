"""API Directory Backend - Serves the catalog of public APIs with search and filters."""

import json
import random
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

app = FastAPI(
    title="Public API Directory",
    description="Comprehensive catalog of publicly available APIs",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load catalog
CATALOG_PATH = Path(__file__).parent.parent / "catalog" / "apis.json"


def load_catalog() -> list[dict]:
    with open(CATALOG_PATH) as f:
        return json.load(f)["apis"]


@app.get("/api/apis")
async def get_apis(
    category: str = Query("", description="Filter by category"),
    auth: str = Query("", description="Filter by auth type"),
    price: str = Query("", description="Filter by price tier"),
    search: str = Query("", description="Search in name, description, tags"),
    cors: str = Query("", description="Filter: true/false for CORS support"),
    min_popularity: int = Query(0, ge=0, le=5, description="Minimum popularity (1-5)"),
    sort: str = Query(
        "name", pattern="^(name|popularity|category|price)$", description="Sort field"
    ),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
):
    """Get all APIs with filters, search, sorting, and pagination."""
    apis = load_catalog()

    # Filters
    if category:
        apis = [a for a in apis if a["category"].lower() == category.lower()]

    if auth:
        apis = [a for a in apis if auth.lower() in a["auth"].lower()]

    if price:
        apis = [a for a in apis if price.lower() in a["price"].lower()]

    if cors:
        is_cors = cors.lower() == "true"
        apis = [a for a in apis if a["cors"] == is_cors]

    if min_popularity:
        apis = [a for a in apis if a["popularity"] >= min_popularity]

    # Search
    if search:
        s = search.lower()
        apis = [
            a
            for a in apis
            if s in a["name"].lower()
            or s in a["description"].lower()
            or s in a["category"].lower()
            or any(s in t.lower() for t in a["tags"])
        ]

    # Sort
    if sort == "popularity":
        apis.sort(key=lambda a: a["popularity"], reverse=True)
    elif sort == "category":
        apis.sort(key=lambda a: a["category"])
    elif sort == "name":
        apis.sort(key=lambda a: a["name"])

    # Stats
    total = len(apis)

    # Pagination
    start = (page - 1) * per_page
    end = start + per_page
    paginated = apis[start:end]

    return {
        "apis": paginated,
        "total": total,
        "page": page,
        "per_page": per_page,
        "has_more": end < total,
    }


@app.get("/api/categories")
async def get_categories():
    """Get all categories with API counts."""
    apis = load_catalog()
    cats = {}
    for a in apis:
        c = a["category"]
        cats[c] = cats.get(c, 0) + 1

    return {
        "categories": [
            {"name": k, "count": v}
            for k, v in sorted(cats.items(), key=lambda x: x[1], reverse=True)
        ],
        "total": len(cats),
    }


@app.get("/api/tags")
async def get_tags():
    """Get all tags with frequency counts."""
    apis = load_catalog()
    tags = {}
    for a in apis:
        for t in a["tags"]:
            tags[t] = tags.get(t, 0) + 1

    return {
        "tags": [
            {"tag": k, "count": v}
            for k, v in sorted(tags.items(), key=lambda x: x[1], reverse=True)
        ],
        "total": len(tags),
    }


@app.get("/api/stats")
async def get_stats():
    """Directory statistics and breakdowns."""
    apis = load_catalog()

    # Auth breakdown
    auth_types = {}
    price_tiers = {"free": 0, "freemium": 0, "paid": 0}
    cors_count = 0
    total_popularity = 0

    for a in apis:
        # Auth
        auth_simple = a["auth"].split("/")[0].strip()
        if auth_simple == "None":
            auth_simple = "No Auth"
        auth_types[auth_simple] = auth_types.get(auth_simple, 0) + 1

        # Price
        if (
            "free" in a["price"].lower()
            and "paid" not in a["price"].lower()
            and "+" not in a["price"]
        ):
            price_tiers["free"] += 1
        elif "free" in a["price"].lower():
            price_tiers["freemium"] += 1
        else:
            price_tiers["paid"] += 1

        if a["cors"]:
            cors_count += 1
        total_popularity += a["popularity"]

    return {
        "total_apis": len(apis),
        "categories": len(set(a["category"] for a in apis)),
        "total_tags": len(set(t for a in apis for t in a["tags"])),
        "auth_breakdown": auth_types,
        "price_breakdown": price_tiers,
        "cors_support": cors_count,
        "avg_popularity": round(total_popularity / len(apis), 1),
        "last_updated": datetime.utcnow().isoformat(),
    }


@app.get("/api/ap/{api_id}", include_in_schema=False)
@app.get("/api/apis/{api_id}")
async def get_api_detail(api_id: str):
    """Get details for a specific API."""
    apis = load_catalog()
    for a in apis:
        if a["id"] == api_id:
            return {"api": a}
    return JSONResponse(status_code=404, content={"error": f"API '{api_id}' not found"})


@app.get("/api/random")
async def get_random_api(
    category: str = Query("", description="Filter by category"),
    count: int = Query(1, ge=1, le=10),
):
    """Get random API(s) for discovery."""
    apis = load_catalog()
    if category:
        apis = [a for a in apis if a["category"].lower() == category.lower()]

    count = min(count, len(apis))
    selected = random.sample(apis, count) if apis else []

    return {"apis": selected}


@app.get("/api/compare")
async def compare_apis(ids: str = Query(..., description="Comma-separated API IDs")):
    """Compare multiple APIs side by side."""
    apis = load_catalog()
    id_list = [i.strip() for i in ids.split(",")]
    found = [a for a in apis if a["id"] in id_list]

    if not found:
        return JSONResponse(
            status_code=404, content={"error": "No matching APIs found"}
        )

    return {
        "apis": found,
        "comparison": {
            "free_count": sum(1 for a in found if "free" in a["price"].lower()),
            "no_auth_count": sum(1 for a in found if a["auth"] == "None"),
            "cors_count": sum(1 for a in found if a["cors"]),
            "avg_popularity": round(
                sum(a["popularity"] for a in found) / len(found), 1
            ),
        },
    }


@app.get("/api/suggestions")
async def get_suggestions(q: str = Query("", description="Partial query")):
    """Autocomplete suggestions for API names."""
    if not q:
        return {"suggestions": []}

    apis = load_catalog()
    q_lower = q.lower()
    suggestions = []

    for a in apis:
        if q_lower in a["name"].lower() or any(q_lower in t.lower() for t in a["tags"]):
            suggestions.append(
                {
                    "id": a["id"],
                    "name": a["name"],
                    "category": a["category"],
                }
            )

        if len(suggestions) >= 10:
            break

    return {"suggestions": suggestions}


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "version": "1.0.0",
        "catalog_size": len(load_catalog()),
        "timestamp": datetime.utcnow().isoformat(),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
