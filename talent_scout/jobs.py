"""Adzuna access with bounded retries and no credential-bearing exception text."""

import html
import re
import time
from datetime import UTC, datetime

import httpx
from langchain_core.tools import tool
from pydantic import ValidationError

from .schemas import Posting, SearchArgs


class JobsError(RuntimeError):
    pass


def plain(value) -> str:
    return html.unescape(re.sub(r"<[^>]*>", "", str(value or ""))).strip()


def number(value):
    try:
        result = float(value)
        return result if 0 < result < 1_000_000_000 else None
    except (ValueError, TypeError):
        return None


def normalize(row: dict, args: SearchArgs) -> Posting:
    created = None
    try:
        created = datetime.fromisoformat(row["created"])
        if created.tzinfo is None:
            created = None
    except (KeyError, ValueError, TypeError, AttributeError):
        pass
    prediction = str(row.get("salary_is_predicted", ""))
    # shortcut: unlabelled API salary units remain unknown until provider conventions are verified.
    period = row.get("salary_period")
    return Posting(
        id="adzuna:" + str(row["id"]),
        title=plain(row["title"]),
        employer=plain((row.get("company") or {}).get("display_name")) or "Unknown employer",
        location=plain((row.get("location") or {}).get("display_name")),
        description=plain(row.get("description"))[:6000],
        url=row["redirect_url"],
        created=created,
        fetched=datetime.now(UTC),
        country=args.country,
        salary_min=number(row.get("salary_min")),
        salary_max=number(row.get("salary_max")),
        salary_predicted={"0": False, "1": True}.get(prediction),
        currency=row.get("salary_currency"),
        period=period if period in {"hour", "month", "year"} else None,
        query=f"{args.keywords} | {args.location}",
    )


class AdzunaClient:
    def __init__(self, app_id: str, app_key: str, transport=None, sleep=time.sleep):
        self.app_id, self.app_key = app_id, app_key
        self.transport, self.sleep = transport, sleep

    def search(self, args: SearchArgs) -> dict:
        params = dict(
            app_id=self.app_id,
            app_key=self.app_key,
            what=args.keywords,
            where=args.location,
            results_per_page=50,
            max_days_old=args.max_days_old,
            **{"content-type": "application/json"},
        )
        url = f"https://api.adzuna.com/v1/api/jobs/{args.country}/search/{args.page}"
        with httpx.Client(timeout=25, transport=self.transport, follow_redirects=False) as client:
            for attempt in range(3):
                try:
                    response = client.get(url, params=params)
                except (httpx.TimeoutException, httpx.NetworkError):
                    if attempt == 2:
                        raise JobsError("Jobs API timed out or could not be reached.") from None
                    self.sleep(2**attempt)
                    continue
                if response.status_code in (401, 403, 410):
                    raise JobsError("Jobs API rejected credentials or access.")
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt == 2:
                        raise JobsError(f"Jobs API unavailable (HTTP {response.status_code}).")
                    try:
                        delay = float(response.headers.get("Retry-After", 2**attempt))
                    except ValueError:
                        delay = 2**attempt
                    if delay > 10:
                        raise JobsError("Jobs API rate limit requires waiting; retry later.")
                    self.sleep(max(0, delay))
                    continue
                if response.status_code != 200:
                    raise JobsError(f"Jobs API request failed (HTTP {response.status_code}).")
                try:
                    payload = response.json()
                    rows = payload["results"]
                    if not isinstance(rows, list):
                        raise ValueError()
                except (ValueError, TypeError, KeyError):
                    raise JobsError("Jobs API returned a malformed response.") from None
                postings, skipped = [], 0
                for row in rows[:50]:
                    try:
                        postings.append(normalize(row, args).model_dump(mode="json"))
                    except (ValidationError, KeyError, TypeError, AttributeError):
                        skipped += 1
                return {
                    "postings": postings,
                    "skipped": skipped,
                    "provider_count": payload.get("count"),
                }
        raise JobsError("Jobs API request did not complete.")


def search_tool(client: AdzunaClient):
    @tool(args_schema=SearchArgs)
    def search_jobs(
        country: str, keywords: str, location: str, max_days_old: int, page: int
    ) -> dict:
        """Search real Adzuna adverts in India, US, or UK. Each page returns up to 50 jobs."""
        return client.search(
            SearchArgs(
                country=country,
                keywords=keywords,
                location=location,
                max_days_old=max_days_old,
                page=page,
            )
        )

    return search_jobs
