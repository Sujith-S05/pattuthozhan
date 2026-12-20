"""Fetch and ingest the daily Tamil Nadu cocoon-market price bulletin.

Run from backend/: python -m jobs.ingest_prices
For a supplied bulletin: python -m jobs.ingest_prices --pdf path\\to\\MKT-DDMMYYYY.pdf
"""
import argparse
import asyncio
import logging
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
from pdfplumber.utils.exceptions import PdfminerException

from app.config import get_settings
from app.db import close_db, init_db
from app.services.price_pipeline import enrich_and_upsert, parse_price_html, parse_price_pdf
from app.utils.time import today_ist

logger = logging.getLogger("pattuthozhan.jobs.prices")

def _bulletin_name(auction_date: date) -> str:
    return f"MKT-{auction_date.strftime('%d%m%Y')}"


def _pdf_links(html: str, page_url: str, auction_date: date) -> list[str]:
    from bs4 import BeautifulSoup

    pattern = re.compile(re.escape(_bulletin_name(auction_date)), re.IGNORECASE)
    soup = BeautifulSoup(html, "html.parser")
    links = []
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]
        label = anchor.get_text(" ", strip=True)
        if pattern.search(f"{href} {label}") and (
            ".pdf" in href.lower() or "pdf" in label.lower()
        ):
            links.append(str(httpx.URL(page_url).join(href)))
    return links


def _published_auction_date(html: str, fallback: date) -> date:
    from bs4 import BeautifulSoup

    text = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
    match = re.search(r"\bDate\s*:\s*(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\b", text, re.IGNORECASE)
    if match is None:
        return fallback
    day, month, year = (int(value) for value in match.groups())
    return date(year, month, day)


async def fetch_daily_rows(auction_date: date, source_url: str, pdf_path: Path | None) -> list[dict]:
    if pdf_path:
        rows = parse_price_pdf(pdf_path.read_bytes(), auction_date.isoformat())
        return rows
    if not source_url:
        raise ValueError(
            "Set TN_SERI_PRICE_URL to a publicly accessible bulletin index/direct PDF URL, "
            "or pass --pdf with the daily MKT-DDMMYYYY bulletin."
        )
    async with httpx.AsyncClient(timeout=45, follow_redirects=True) as client:
        response = await client.get(source_url)
        response.raise_for_status()
        html = response.content
        if (
            "application/pdf" in response.headers.get("content-type", "").lower()
            or str(response.url).lower().endswith(".pdf")
            or response.content.startswith(b"%PDF-")
        ):
            return parse_price_pdf(html, auction_date.isoformat())
        bulletin_date = _published_auction_date(response.text, auction_date)
        date_text = bulletin_date.isoformat()
        try:
            rows = parse_price_html(html, date_text)
            for row in rows:
                row["source_tier"] = "SCRAPER"
                row["source_confidence"] = 0.85
            return rows
        except ValueError as html_error:
            links = _pdf_links(response.text, str(response.url), bulletin_date)
            for link in links:
                pdf_response = await client.get(link)
                pdf_response.raise_for_status()
                try:
                    return parse_price_pdf(pdf_response.content, date_text)
                except ValueError:
                    logger.warning("Could not parse matched daily price PDF at %s", link)
            raise ValueError(
                f"No parseable { _bulletin_name(bulletin_date) } daily bulletin was found at {source_url}; "
                f"HTML parser reported: {html_error}"
            ) from html_error


async def run(auction_date: date, source_url: str, pdf_path: Path | None) -> dict[str, int | str]:
    rows = await fetch_daily_rows(auction_date, source_url, pdf_path)
    await init_db()
    try:
        changed = await enrich_and_upsert(rows)
        return {"auction_date": rows[0]["auction_date"], "parsed": len(rows), "upserted": changed}
    finally:
        await close_db()


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest the TN daily cocoon-market price bulletin.")
    parser.add_argument("--date", help="auction date in YYYY-MM-DD (default: yesterday IST)")
    parser.add_argument(
        "--source-url",
        default=get_settings().tn_seri_price_url,
        help="Public bulletin index or direct PDF URL (default: TN_SERI_PRICE_URL)",
    )
    parser.add_argument("--pdf", type=Path, help="ingest a local MKT-DDMMYYYY PDF instead of fetching the site")
    args = parser.parse_args()
    try:
        auction_date = date.fromisoformat(args.date) if args.date else today_ist() - timedelta(days=1)
        result = asyncio.run(run(auction_date, args.source_url, args.pdf))
    except (ValueError, httpx.HTTPError, OSError, PdfminerException) as exc:
        parser.exit(1, f"Price ingestion failed: {exc}\n")
    print(
        f"Price ingestion complete for {result['auction_date']}: "
        f"{result['parsed']} rows, {result['upserted']} upserted."
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
