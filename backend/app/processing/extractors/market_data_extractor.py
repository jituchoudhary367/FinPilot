"""OHLCV market data extractor supporting quote/bar payloads."""

from typing import Any

from app.core.processing_types import ProcessingDomain
from app.processing.extractors.base import BaseExtractor
from app.processing.parsers.period_parser import parse_date_strict
from app.schemas.processing import ExtractedMarketObservation, ExtractionBatchResult


class MarketDataExtractor(BaseExtractor):
    """Extracts structured OHLCV market observations cleanly without fabricating fields."""

    domain = ProcessingDomain.MARKET_DATA

    def extract(self, payload: dict[str, Any], *, provider_code: str) -> ExtractionBatchResult:
        batch = ExtractionBatchResult(domain=self.domain)
        default_ticker = payload.get("ticker") or payload.get("symbol")
        default_exchange = payload.get("exchange")
        default_currency = payload.get("currency")
        default_freq = str(payload.get("frequency") or payload.get("data_frequency") or "daily")
        default_pub = parse_date_strict(payload.get("publication_date"))

        rows = payload.get("observations") or payload.get("bars")
        if rows is None and all(k in payload for k in ("open", "high", "low", "close")):
            rows = [payload]

        if not isinstance(rows, list):
            batch.record_errors.append(
                {"error": "Market payload missing 'observations'/'bars' list or OHLC bar fields"}
            )
            return batch

        for idx, item in enumerate(rows):
            if not isinstance(item, dict):
                batch.record_errors.append({"index": idx, "error": "Market bar must be an object"})
                continue
            ticker = item.get("ticker") or item.get("symbol") or default_ticker
            ts = item.get("observation_timestamp") or item.get("timestamp") or item.get("date")
            if not ticker or ts is None:
                batch.record_errors.append(
                    {"index": idx, "error": "Market observation missing ticker or timestamp"}
                )
                continue
            if any(k not in item for k in ("open", "high", "low", "close")):
                batch.record_errors.append(
                    {"index": idx, "error": "Market observation missing open/high/low/close fields"}
                )
                continue
            batch.market_observations.append(
                ExtractedMarketObservation(
                    ticker=str(ticker).strip().upper(),
                    exchange=item.get("exchange") or default_exchange,
                    observation_timestamp=ts,
                    open_raw=item.get("open"),
                    high_raw=item.get("high"),
                    low_raw=item.get("low"),
                    close_raw=item.get("close"),
                    adjusted_close_raw=item.get("adjusted_close"),
                    volume_raw=item.get("volume"),
                    currency_raw=item.get("currency") or default_currency,
                    frequency=str(
                        item.get("frequency") or item.get("data_frequency") or default_freq
                    ),
                    publication_date=parse_date_strict(item.get("publication_date")) or default_pub,
                    provider_metadata={"provider_code": provider_code, "index": idx},
                )
            )
        return batch
