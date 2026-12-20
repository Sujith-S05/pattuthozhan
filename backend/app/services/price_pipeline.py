"""Parsing, validation and persistence helpers for daily cocoon-market prices."""
import io
import re
from datetime import date, timedelta
from statistics import fmean
from typing import Any, Self

import pdfplumber
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field, model_validator
from pymongo import UpdateOne

from app.config import get_settings
from app.db import get_client
from app.models import CocoonMarketPrice
from app.models.common import IsoDate, SilkwormVariety, SourceTier, UtcDatetime
from app.services.price_rules import is_anomalous, validate_rates
from app.services.reference_data import load_markets
from app.utils.time import today_ist, utcnow

_NUMBER = re.compile(r"(?<![A-Za-z])[-+]?\d[\d,]*(?:\.\d+)?")
_VARIETY_ALIASES = {
    "BIVOLTINE": SilkwormVariety.BIVOLTINE_CSR,
    "BIVOLTINE CSR": SilkwormVariety.BIVOLTINE_CSR,
    "CSR": SilkwormVariety.BIVOLTINE_CSR,
    "CROSS BREED": SilkwormVariety.CROSS_BREED,
    "CROSSBREED": SilkwormVariety.CROSS_BREED,
    "CB": SilkwormVariety.CROSS_BREED,
}


class ParsedPriceRow(BaseModel):
    market_code: str = Field(pattern=r"^TN_[A-Z_]+$")
    auction_date: IsoDate
    variety: SilkwormVariety
    min_rate_inr: float = Field(ge=100, le=1500)
    max_rate_inr: float = Field(ge=100, le=1500)
    avg_rate_inr: float = Field(ge=100, le=1500)
    qty_transacted_kg: float = Field(default=0, ge=0)
    defective_qty_kg: float = Field(default=0, ge=0)
    source_tier: SourceTier = SourceTier.PDF_OCR
    source_confidence: float = Field(default=0.9, ge=0, le=1)
    anomaly_flagged: bool = False
    verified: bool = False
    ingested_at: UtcDatetime = Field(default_factory=utcnow)

    @model_validator(mode="after")
    def validate_consistency(self) -> Self:
        problems = validate_rates(self.min_rate_inr, self.avg_rate_inr, self.max_rate_inr)
        if self.defective_qty_kg > self.qty_transacted_kg:
            problems.append("defective_qty_kg cannot exceed qty_transacted_kg")
        if problems:
            raise ValueError("; ".join(problems))
        return self


def _key(value: str) -> str:
    return re.sub(r"[^A-Z0-9]+", " ", value.upper()).strip()


def market_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for market in load_markets():
        code = market["market_code"]
        names = [code, market["name_en"], market.get("district", ""), *market.get("aliases", [])]
        for name in names:
            if name:
                lookup[_key(name)] = code
                lookup[_key(name).replace(" ", "")] = code
    # Common variations that occur in the Government's daily market files.
    lookup[_key("Vaniambadi")] = "TN_VANIYAMBADI"
    lookup[_key("Gobi Chettipalayam")] = "TN_GOBICHETTIPALAYAM"
    return lookup


def _market_code(value: str, lookup: dict[str, str]) -> str | None:
    candidate = _key(value)
    return lookup.get(candidate) or lookup.get(candidate.replace(" ", ""))


def _variety(value: str) -> SilkwormVariety | None:
    text = _key(value)
    for label, variety in _VARIETY_ALIASES.items():
        if label in text:
            return variety
    return None


def _header_index(headers: list[str], names: tuple[str, ...]) -> int | None:
    for index, header in enumerate(headers):
        normalized = _key(header)
        if any(name in normalized for name in names):
            return index
    return None


def _parse_table_rows(rows: list[list[Any]], auction_date: str) -> list[dict[str, Any]]:
    if not rows:
        return []
    cleaned = [[str(cell or "").strip() for cell in row] for row in rows]
    lookup = market_lookup()
    parsed: list[dict[str, Any]] = []
    header_row = next(
        (i for i, row in enumerate(cleaned[:5]) if any("MARKET" in _key(cell) for cell in row)),
        None,
    )
    if header_row is None:
        return _parse_text_lines([" | ".join(row) for row in cleaned], auction_date)
    headers = [_key(cell) for cell in cleaned[header_row]]
    market_col = _header_index(headers, ("MARKET", "CENTRE", "CENTER", "LOCATION"))
    if market_col is not None:
        grouped_rows = _parse_grouped_variety_rows(cleaned, header_row, market_col, auction_date, lookup)
        if grouped_rows is not None:
            return grouped_rows
    variety_col = _header_index(headers, ("VARIETY", "COCOON TYPE", "TYPE"))
    min_col = _header_index(headers, ("MIN", "LOWEST"))
    max_col = _header_index(headers, ("MAX", "HIGHEST"))
    avg_col = _header_index(headers, ("AVG", "AVERAGE", "MEAN"))
    qty_col = _header_index(headers, ("QUANTITY", "QTY", "TRANSACTED", "ARRIVAL"))
    defective_col = _header_index(headers, ("DEFECTIVE", "DAMAGED", "DEFECT"))
    if market_col is None or avg_col is None:
        return _parse_text_lines([" | ".join(row) for row in cleaned[header_row + 1 :]], auction_date)

    active_market: str | None = None
    for row in cleaned[header_row + 1 :]:
        if market_col >= len(row):
            continue
        market_text = row[market_col]
        active_market = _market_code(market_text, lookup) or active_market
        if active_market is None:
            continue
        row_text = " ".join(row)
        variety = _variety(row[variety_col]) if variety_col is not None and variety_col < len(row) else None
        variety = variety or _variety(row_text)
        if variety is None:
            continue
        values = [_cell_number(row, index) for index in (min_col, max_col, avg_col)]
        if values[2] is None:
            continue
        avg = values[2]
        min_rate = values[0] if values[0] is not None else avg
        max_rate = values[1] if values[1] is not None else avg
        qty = _cell_number(row, qty_col) if qty_col is not None else 0.0
        defective = _cell_number(row, defective_col) if defective_col is not None else 0.0
        parsed.append(_raw_row(active_market, auction_date, variety, min_rate, max_rate, avg, qty, defective))
    return parsed


def _parse_grouped_variety_rows(
    rows: list[list[str]],
    header_row: int,
    market_col: int,
    auction_date: str,
    lookup: dict[str, str],
) -> list[dict[str, Any]] | None:
    if header_row + 1 >= len(rows):
        return None
    varieties: list[SilkwormVariety] = []
    for label in rows[header_row][market_col + 1 :]:
        variety = _variety(label)
        if variety is None:
            return None
        varieties.append(variety)
    subheaders = [_key(label) for label in rows[header_row + 1]]
    expected_subheaders = ["MIN", "MAX", "AVG"] * len(varieties)
    if not varieties or subheaders != expected_subheaders:
        return None

    parsed: list[dict[str, Any]] = []
    active_market: str | None = None
    for row in rows[header_row + 2 :]:
        if market_col >= len(row):
            continue
        active_market = _market_code(row[market_col], lookup) or active_market
        if active_market is None:
            continue
        for group_index, variety in enumerate(varieties):
            first_column = market_col + 1 + group_index * 3
            values = [_cell_number(row, first_column + offset) for offset in range(3)]
            if values[2] is None:
                continue
            average = values[2]
            parsed.append(
                _raw_row(
                    active_market,
                    auction_date,
                    variety,
                    values[0] if values[0] is not None else average,
                    values[1] if values[1] is not None else average,
                    average,
                )
            )
    return parsed


def _cell_number(row: list[str], index: int | None) -> float | None:
    if index is None or index >= len(row):
        return None
    matches = _NUMBER.findall(row[index].replace("₹", "").replace("Rs.", ""))
    return float(matches[0].replace(",", "")) if matches else None


def _raw_row(
    market_code: str,
    auction_date: str,
    variety: SilkwormVariety,
    min_rate: float,
    max_rate: float,
    avg_rate: float,
    quantity: float | None = 0.0,
    defective: float | None = 0.0,
) -> dict[str, Any]:
    return {
        "market_code": market_code,
        "auction_date": auction_date,
        "variety": variety,
        "min_rate_inr": min_rate,
        "max_rate_inr": max_rate,
        "avg_rate_inr": avg_rate,
        "qty_transacted_kg": quantity or 0.0,
        "defective_qty_kg": defective or 0.0,
    }


def _parse_text_lines(lines: list[str], auction_date: str) -> list[dict[str, Any]]:
    lookup = market_lookup()
    parsed: list[dict[str, Any]] = []
    for line in lines:
        variety = _variety(line)
        if variety is None:
            continue
        market = next(
            (code for name, code in sorted(lookup.items(), key=lambda item: -len(item[0])) if name and name in _key(line)),
            None,
        )
        if market is None:
            continue
        values = [float(value.replace(",", "")) for value in _NUMBER.findall(line)]
        # Text layout commonly renders: market, variety, min, max, average, quantity.
        if len(values) < 3:
            continue
        rates = values[-4:-1] if len(values) >= 4 else values[:3]
        min_rate, max_rate, avg_rate = rates
        quantity = values[-1] if len(values) >= 4 else 0
        parsed.append(_raw_row(market, auction_date, variety, min_rate, max_rate, avg_rate, quantity))
    return parsed


def parse_price_html(content: bytes | str, auction_date: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(content, "html.parser")
    rows = []
    for table in soup.find_all("table"):
        rows.extend(_parse_table_rows([[cell.get_text(" ", strip=True) for cell in row.find_all(["th", "td"])]
                                      for row in table.find_all("tr")], auction_date))
    if not rows:
        rows = _parse_text_lines([line.strip() for line in soup.get_text("\n").splitlines() if line.strip()], auction_date)
    return validate_price_rows(rows)


def parse_price_pdf(content: bytes, auction_date: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables() or []:
                rows.extend(_parse_table_rows(table, auction_date))
            if not rows and page.extract_text():
                rows.extend(_parse_text_lines(page.extract_text().splitlines(), auction_date))
    return validate_price_rows(rows)


def validate_price_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    accepted: list[dict[str, Any]] = []
    failures: list[str] = []
    known_market_codes = {market["market_code"] for market in load_markets()}
    for index, row in enumerate(rows, start=1):
        try:
            if row.get("market_code") not in known_market_codes:
                raise ValueError(f"unknown Tamil Nadu market code: {row.get('market_code')}")
            min_rate, avg_rate, max_rate = (
                float(row["min_rate_inr"]),
                float(row["avg_rate_inr"]),
                float(row["max_rate_inr"]),
            )
            problems = validate_rates(min_rate, avg_rate, max_rate)
            if problems:
                failures.append(f"row {index}: {'; '.join(problems)}")
                continue
            # Validate the remaining schema before any DB writes occur.
            normalized = dict(row)
            normalized.setdefault("source_tier", SourceTier.PDF_OCR)
            normalized.setdefault("source_confidence", 0.9)
            normalized.setdefault("anomaly_flagged", False)
            normalized.setdefault("verified", False)
            normalized.setdefault("ingested_at", utcnow())
            validated = ParsedPriceRow(**normalized)
            accepted.append(validated.model_dump(exclude_none=True))
        except (KeyError, TypeError, ValueError) as exc:
            failures.append(f"row {index}: {exc}")
    if failures:
        raise ValueError("Invalid price data: " + "; ".join(failures[:10]))
    if not accepted:
        raise ValueError("No market price rows found in the supplied document.")
    keys = [(row["market_code"], row["auction_date"], row["variety"]) for row in accepted]
    if len(set(keys)) != len(keys):
        raise ValueError("Price submission contains duplicate market/date/variety rows.")
    return accepted


async def enrich_and_upsert(rows: list[dict[str, Any]]) -> int:
    """Flag rolling anomalies and idempotently upsert rows by market/date/variety."""
    collection = get_client().get_default_database(default=get_settings().mongodb_db_name)[
        "cocoon_market_prices"
    ]
    operations: list[UpdateOne] = []
    for row in rows:
        auction_day = date.fromisoformat(row["auction_date"])
        prior = await CocoonMarketPrice.find(
            {
                "market_code": row["market_code"],
                "variety": row["variety"],
                "auction_date": {
                    "$gte": (auction_day - timedelta(days=7)).isoformat(),
                    "$lt": auction_day.isoformat(),
                },
                "anomaly_flagged": False,
            }
        ).to_list()
        average = float(row["avg_rate_inr"])
        anomaly = is_anomalous(average, [price.avg_rate_inr for price in prior])
        row["anomaly_flagged"] = anomaly
        row["verified"] = bool(row.get("verified", False)) and not anomaly
        row["ingested_at"] = utcnow()
        row["variety"] = row["variety"].value if isinstance(row["variety"], SilkwormVariety) else row["variety"]
        operations.append(
            UpdateOne(
                {
                    "market_code": row["market_code"],
                    "auction_date": row["auction_date"],
                    "variety": row["variety"],
                },
                {"$set": row},
                upsert=True,
            )
        )
    if operations:
        result = await collection.bulk_write(operations, ordered=False)
        return result.upserted_count + result.modified_count
    return 0


def rolling_average(prices: list[CocoonMarketPrice], reference_date: date | None = None) -> float | None:
    reference = reference_date or today_ist()
    lower_bound = (reference - timedelta(days=6)).isoformat()
    values = [
        item.avg_rate_inr
        for item in prices
        if lower_bound <= item.auction_date <= reference.isoformat() and not item.anomaly_flagged
    ]
    return round(fmean(values), 2) if values else None
