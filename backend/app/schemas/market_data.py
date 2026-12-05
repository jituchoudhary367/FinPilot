"""Market data observation request and response schemas."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.reference_data import MarketDataFrequency


class MarketDataCreateRequest(BaseModel):
    """Create a normalized OHLCV market observation in the active workspace."""

    security_id: UUID
    observation_timestamp: datetime
    open_price: Decimal = Field(ge=0, max_digits=20, decimal_places=6)
    high_price: Decimal = Field(ge=0, max_digits=20, decimal_places=6)
    low_price: Decimal = Field(ge=0, max_digits=20, decimal_places=6)
    close_price: Decimal = Field(ge=0, max_digits=20, decimal_places=6)
    adjusted_close: Decimal | None = Field(default=None, ge=0, max_digits=20, decimal_places=6)
    volume: Decimal | None = Field(default=None, ge=0, max_digits=24, decimal_places=4)
    currency: str = Field(min_length=3, max_length=10)
    data_frequency: MarketDataFrequency
    source_id: UUID
    evidence_id: UUID | None = None

    @field_validator("observation_timestamp")
    @classmethod
    def ensure_utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @model_validator(mode="after")
    def validate_ohlc_bounds(self) -> "MarketDataCreateRequest":
        if self.low_price > self.high_price:
            raise ValueError("low_price must not exceed high_price")
        if not (self.low_price <= self.open_price <= self.high_price):
            raise ValueError("open_price must fall within [low_price, high_price]")
        if not (self.low_price <= self.close_price <= self.high_price):
            raise ValueError("close_price must fall within [low_price, high_price]")
        return self


class MarketDataResponse(BaseModel):
    """Serialized market data observation."""

    id: UUID
    workspace_id: UUID
    security_id: UUID
    observation_timestamp: datetime
    open_price: Decimal
    high_price: Decimal
    low_price: Decimal
    close_price: Decimal
    adjusted_close: Decimal | None
    volume: Decimal | None
    currency: str
    data_frequency: MarketDataFrequency
    source_id: UUID
    evidence_id: UUID | None
    created_at: datetime
