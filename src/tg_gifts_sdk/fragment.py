"""
Fragment.com collectible gifts async client.

Provides async access to Fragment's gift collectibles API.
Fragment is the official Telegram platform for trading usernames, numbers, and gifts.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Optional

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from tg_gifts_sdk.auth import FragmentAuth
from tg_gifts_sdk.config import ClientConfig, RateLimiter
from tg_gifts_sdk.models import (
    Asset,
    FloorStats,
    Gift,
    Listing,
    SortOrder,
    Trait,
    Venue,
)


class FragmentAPIError(Exception):
    """Base exception for Fragment API errors."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class FragmentRateLimitError(FragmentAPIError):
    """Raised when rate limited."""

    pass


class FragmentClient:
    """
    Async client for Fragment.com gift collectibles API.

    Provides access to gift listings, floor prices, and collection stats
    on the official Telegram Fragment platform.

    Note: Fragment primarily uses web scraping/API endpoints. Authentication
    requires the hash parameter from your Fragment session cookies.

    Example:
        async with FragmentClient(auth=FragmentAuth(hash="your_hash")) as client:
            listings = await client.get_listings(gift_name="Plush Pepe")
            async for listing in client.stream_listings(gift_name="Plush Pepe"):
                print(listing.price_ton)
    """

    BASE_URL = "https://fragment.com"
    API_URL = "https://fragment.com/api"

    def __init__(
        self,
        auth: Optional[FragmentAuth] = None,
        config: Optional[ClientConfig] = None,
    ) -> None:
        self.auth = auth
        self.config = config or ClientConfig()
        self._client: Optional[httpx.AsyncClient] = None
        self._rate_limiter: RateLimiter = RateLimiter(
            self.config.get_rate_limit("fragment")
        )

    async def __aenter__(self) -> FragmentClient:
        """Async context manager entry."""
        self._client = httpx.AsyncClient(
            timeout=self.config.get_timeout(),
            proxy=self.config.get_proxy(),
        )
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Async context manager exit."""
        if self._client:
            await self._client.aclose()
            self._client = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self.config.get_timeout(),
                proxy=self.config.get_proxy(),
            )
        return self._client

    def _get_headers(self) -> dict[str, str]:
        """Get request headers."""
        headers = {
            "authority": "fragment.com",
            "accept": "application/json, text/plain, */*",
            "accept-language": "en-US,en;q=0.9",
            "content-type": "application/x-www-form-urlencoded",
            "origin": "https://fragment.com",
            "referer": "https://fragment.com/",
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "user-agent": self.config.user_agent,
        }
        if self.auth:
            headers.update(self.auth.get_headers())
        return headers

    def _get_hash(self) -> str:
        """Get API hash parameter."""
        return self.auth.get_hash() if self.auth else ""

    async def _request(
        self,
        method: str,
        url: str,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Make an HTTP request with retry and rate limiting."""
        await self._rate_limiter.acquire()

        async def _do_request() -> httpx.Response:
            return await self.client.request(
                method,
                url,
                headers=self._get_headers(),
                **kwargs,
            )

        retry = AsyncRetrying(
            stop=stop_after_attempt(self.config.retry.max_attempts),
            wait=wait_exponential(
                min=self.config.retry.wait_min,
                max=self.config.retry.wait_max,
            ),
            retry=retry_if_exception_type(httpx.HTTPStatusError),
            reraise=True,
        )

        response: httpx.Response
        try:
            async for attempt in retry:
                with attempt:
                    response = await _do_request()
                    if response.status_code in (403, 429):
                        raise httpx.HTTPStatusError(
                            "Rate limited",
                            request=response.request,
                            response=response,
                        )
                    response.raise_for_status()
                    return response
        except httpx.HTTPStatusError as e:
            if e.response.status_code in (403, 429):
                raise FragmentRateLimitError(
                    f"Fragment rate limited (status {e.response.status_code})",
                    status_code=e.response.status_code,
                ) from e
            raise FragmentAPIError(
                f"Request failed: {e}",
                status_code=e.response.status_code,
            ) from e
        except httpx.HTTPError as e:
            raise FragmentAPIError(f"Request error: {e}") from e

        return response.json()  # type: ignore[return-value]

    async def get_collections(self) -> list[dict[str, Any]]:
        """
        Get all available gift collections.

        Returns:
            List of collection metadata
        """
        url = f"{self.API_URL}"

        params: dict[str, Any] = {
            "hash": self._get_hash(),
            "method": "getStarGiftCollections",
        }

        response = await self._request("POST", url, data=params)
        return response.get("collections", [])

    async def get_listings(
        self,
        gift_name: Optional[str] = None,
        collection: Optional[str] = None,
        page: int = 1,
        limit: int = 30,
        sort: SortOrder = SortOrder.PRICE_ASC,
    ) -> list[Listing]:
        """
        Get listings from Fragment.

        Args:
            gift_name: Filter by gift name (e.g., "Plush Pepe")
            collection: Filter by collection name
            page: Page number
            limit: Results per page
            sort: Sort order

        Returns:
            List of Listing objects
        """
        # Convert gift name to Fragment format
        if gift_name:
            gift_name = gift_name.replace(" ", "")

        url = f"{self.API_URL}"

        params: dict[str, Any] = {
            "hash": self._get_hash(),
            "method": "searchStarGifts",
            "page": str(page),
            "limit": str(min(limit, 30)),
        }

        if gift_name:
            params["query"] = gift_name

        if collection:
            params["collection"] = collection

        # Sort mapping
        sort_mapping = {
            SortOrder.PRICE_ASC: "price_asc",
            SortOrder.PRICE_DESC: "price_desc",
            SortOrder.LATEST: "date_desc",
            SortOrder.RARITY: "rarity_desc",
        }
        params["sort"] = sort_mapping.get(sort, "price_asc")

        response = await self._request("POST", url, data=params)

        items = response.get("gifts", [])
        return [self._parse_listing(item) for item in items]

    async def stream_listings(
        self,
        gift_name: Optional[str] = None,
        collection: Optional[str] = None,
        sort: SortOrder = SortOrder.PRICE_ASC,
        max_pages: Optional[int] = None,
    ) -> AsyncIterator[Listing]:
        """
        Stream listings with automatic pagination.

        Args:
            gift_name: Filter by gift name
            collection: Filter by collection
            sort: Sort order
            max_pages: Maximum pages to fetch

        Yields:
            Listing objects
        """
        page = 1
        pages_fetched = 0

        while True:
            if max_pages and pages_fetched >= max_pages:
                break

            listings = await self.get_listings(
                gift_name=gift_name,
                collection=collection,
                page=page,
                sort=sort,
            )

            if not listings:
                break

            for listing in listings:
                yield listing

            pages_fetched += 1
            page += 1

    async def get_gift_details(
        self,
        gift_id: str,
    ) -> Gift:
        """
        Get detailed information about a specific gift.

        Args:
            gift_id: Fragment gift ID in format "GiftName-123"

        Returns:
            Gift object with full details
        """
        # Parse gift name from gift_id (e.g., "PlushPepe-1" -> "PlushPepe")
        match = re.match(r"([A-Za-z]+)-(\d+)", gift_id)
        if match:
            gift_name_raw = match.group(1)
            gift_num = int(match.group(2))
        else:
            gift_name_raw = gift_id
            gift_num = None

        url = f"{self.BASE_URL}/nft/{gift_id}.json"

        try:
            response = await self._request("GET", url)
            return self._parse_gift(response, gift_name_raw, gift_num)
        except FragmentAPIError:
            # Fallback to HTML parsing
            url = f"{self.BASE_URL}/nft/{gift_id}"
            response = await self._request("GET", url)
            return self._parse_gift_from_html(response, gift_name_raw, gift_num)

    async def get_floor_stats(
        self,
        gift_name: Optional[str] = None,
    ) -> list[FloorStats]:
        """
        Get floor price statistics for collections.

        Args:
            gift_name: Filter by gift name

        Returns:
            List of FloorStats
        """
        url = f"{self.API_URL}"

        params: dict[str, Any] = {
            "hash": self._get_hash(),
            "method": "getStarGiftCollections",
        }

        response = await self._request("POST", url, data=params)

        collections = response.get("collections", [])
        results: list[FloorStats] = []

        for coll in collections:
            name = coll.get("name", "")
            # Convert to readable format
            gift_name = self._normalize_gift_name(name)

            if gift_name and gift_name:
                if gift_name and gift_name.lower() != gift_name.lower():
                    continue

            results.append(
                FloorStats(
                    gift_name=gift_name or name,
                    model=None,
                    floor_price=coll.get("floor"),
                    count=coll.get("count", 0),
                    rarity=None,
                    venue=Venue.FRAGMENT,
                    raw=coll,
                )
            )

        return results

    async def get_user_gifts(
        self,
        username: str,
    ) -> list[Gift]:
        """
        Get gifts owned by a specific user.

        Args:
            username: Telegram username

        Returns:
            List of Gift objects
        """
        url = f"{self.API_URL}"

        params: dict[str, Any] = {
            "hash": self._get_hash(),
            "method": "getUserStarGifts",
            "username": username,
        }

        response = await self._request("POST", url, data=params)

        items = response.get("gifts", [])
        return [self._parse_gift(item, "", None) for item in items]

    def _normalize_gift_name(self, name: str) -> str:
        """Convert Fragment gift name to readable format."""
        # Fragment uses no spaces (e.g., "PlushPepe")
        # Convert to readable (e.g., "Plush Pepe")
        # Insert space before capital letters
        spaced = re.sub(r"(?<!^)(?=[A-Z])", " ", name)
        return spaced

    def _parse_listing(self, data: dict[str, Any]) -> Listing:
        """Parse a listing from API response."""
        traits: list[Trait] = []

        # Parse traits
        model = data.get("model", "")
        backdrop = data.get("backdrop", "")
        symbol = data.get("symbol", "")

        if model:
            traits.append(Trait(trait_type="model", name=model))

        if backdrop:
            traits.append(Trait(trait_type="backdrop", name=backdrop))

        if symbol:
            traits.append(Trait(trait_type="symbol", name=symbol))

        # Parse time
        listing_time = None
        ts = data.get("date") or data.get("listed_at")
        if ts:
            try:
                if isinstance(ts, (int, float)):
                    listing_time = datetime.fromtimestamp(ts, tz=timezone.utc)
                else:
                    listing_time = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            except (ValueError, TypeError):
                pass

        # Parse price
        price_ton = data.get("price")
        if price_ton and isinstance(price_ton, (int, float)):
            # Fragment may return price in nanos
            if price_ton > 1000000000:
                price_ton = price_ton / 1_000_000_000

        # Get gift name
        gift_id = data.get("id", "")
        gift_name_raw = self._normalize_gift_name(
            data.get("name", data.get("gift_name", ""))
        )

        # Extract number from id (e.g. "PlushPepe-123" → 123)
        gift_num = None
        match = re.search(r"[-#](\d+)$", str(gift_id))
        if match:
            gift_num = int(match.group(1))

        return Listing(
            gift_id=str(gift_id),
            gift_num=gift_num,
            gift_name=gift_name_raw,
            model=traits[0].name if len(traits) > 0 and traits[0].trait_type == "model" else None,
            backdrop=traits[1].name if len(traits) > 1 and traits[1].trait_type == "backdrop" else None,
            symbol=traits[2].name if len(traits) > 2 and traits[2].trait_type == "symbol" else None,
            price_ton=price_ton,
            asset=Asset.TON,
            seller=data.get("owner") or data.get("seller"),
            listing_time=listing_time,
            venue=Venue.FRAGMENT,
            traits=tuple(traits),
            raw=data,
        )

    def _parse_gift(
        self,
        data: dict[str, Any],
        gift_name: str = "",
        gift_num: Optional[int] = None,
    ) -> Gift:
        """Parse gift details from API response."""
        traits: list[Trait] = []

        model = data.get("model", "")
        backdrop = data.get("backdrop", "")
        symbol = data.get("symbol", "")

        if model:
            traits.append(Trait(trait_type="model", name=model))

        if backdrop:
            traits.append(Trait(trait_type="backdrop", name=backdrop))

        if symbol:
            traits.append(Trait(trait_type="symbol", name=symbol))

        return Gift(
            gift_id=str(data.get("id", "")),
            gift_num=gift_num,
            name=gift_name,
            model=traits[0].name if len(traits) > 0 and traits[0].trait_type == "model" else None,
            backdrop=traits[1].name if len(traits) > 1 and traits[1].trait_type == "backdrop" else None,
            symbol=traits[2].name if len(traits) > 2 and traits[2].trait_type == "symbol" else None,
            price=data.get("price"),
            owner=data.get("owner"),
            traits=tuple(traits),
            venue=Venue.FRAGMENT,
            raw=data,
        )

    def _parse_gift_from_html(
        self,
        html: str,
        gift_name: str = "",
        gift_num: Optional[int] = None,
    ) -> Gift:
        """Parse gift details from HTML page."""
        # Extract meta tags
        traits: list[Trait] = []

        # Look for model/backdrop/symbol in description meta
        model_match = re.search(r"Model:\s*([^<\n]+)", html)
        if model_match:
            traits.append(Trait(trait_type="model", name=model_match.group(1).strip()))

        backdrop_match = re.search(r"Backdrop:\s*([^<\n]+)", html)
        if backdrop_match:
            traits.append(Trait(trait_type="backdrop", name=backdrop_match.group(1).strip()))

        symbol_match = re.search(r"Symbol:\s*([^<\n]+)", html)
        if symbol_match:
            traits.append(Trait(trait_type="symbol", name=symbol_match.group(1).strip()))

        return Gift(
            gift_id="",
            gift_num=gift_num,
            name=gift_name,
            model=traits[0].name if len(traits) > 0 and traits[0].trait_type == "model" else None,
            backdrop=traits[1].name if len(traits) > 1 and traits[1].trait_type == "backdrop" else None,
            symbol=traits[2].name if len(traits) > 2 and traits[2].trait_type == "symbol" else None,
            traits=tuple(traits),
            venue=Venue.FRAGMENT,
            raw={"html_parsed": True},
        )
