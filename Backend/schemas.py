
from typing import Literal
from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class ProductVariant(BaseModel):
    colour: str | None = None
    ram: int | None = Field(default=None, gt=0)
    storage: int | None = Field(default=None, gt=0)


class RetailerProduct(BaseModel):
    retailer: str

    product_title: str

    variant: ProductVariant | None = None

    listed_price: float | None = Field(default=None, ge=0)
    mrp: float | None = Field(default=None, ge=0)

    discount_percentage: float | None = Field(
        default=None,
        ge=0,
        le=100
    )

    seller: str | None = None
    availability: str | None = None
    delivery_estimate: str | None = None

    offers_raw: str | None = None

    effective_price: float | None = Field(
        default=None,
        ge=0
    )

    product_url: HttpUrl

    retrieved_at: datetime

    status: Literal[
        "retrieved",
        "out_of_stock",
        "blocked",
        "failed",
        "unverified"
    ] = "unverified"
