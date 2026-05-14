"""
Portals Marketplace async client.

Provides async access to Portals' gift marketplace API.
Portals is an off-chain marketplace accessible via @portals bot or portals-market.com.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Optional

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from tg_gifts_sdk.auth import PortalsAuth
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


class PortalsAPIError(Exception):
    """Base exception for Portals API errors."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class PortalsRateLimitError(PortalsAPIError):
    """Raised when rate limited."""

    pass


class PortalsClient:
    """
    Async client for Portals Marketplace API.

    Provides access to gift listings, floor prices, and authenticated
    operations on the Portals platform.

    Example:
        async with PortalsClient() as client:
            listings = await client.get_listings(gift_name="Plush Pepe")
            async for listing in client.stream_listings(gift_name="Plush Pepe"):
                print(listing.price_ton)
    """

    BASE_URL = "https://portals-market.com/api"
    BOT_URL = "https://t.me/portals"

    def __init__(
        self,
        auth: Optional[PortalsAuth] = None,
        config: Optional[ClientConfig] = None,
    ) -> None:
        self.auth = auth
        self.config = config or ClientConfig()
        self._client: Optional[httpx.AsyncClient] = None
        self._rate_limiter: RateLimiter = RateLimiter(
            self.config.get_rate_limit("portals")
        )

    async def __aenter__(self) -> PortalsClient:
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
            "authority": "portals-market.com",
            "accept": "application/json, text/plain, */*",
            "accept-language": "en-US,en;q=0.9",
            "content-type": "application/json",
            "origin": "https://portals-market.com",
            "referer": "https://portals-market.com/",
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "user-agent": self.config.user_agent,
        }
        if self.auth:
            headers.update(self.auth.get_headers())
        return headers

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
                raise PortalsRateLimitError(
                    f"Portals rate limited (status {e.response.status_code})",
                    status_code=e.response.status_code,
                ) from e
            raise PortalsAPIError(
                f"Request failed: {e}",
                status_code=e.response.status_code,
            ) from e
        except httpx.HTTPError as e:
            raise PortalsAPIError(f"Request error: {e}") from e

        return response.json()  # type: ignore[return-value]

    async def get_listings(
        self,
        gift_name: Optional[str] = None,
        model: Optional[str] = None,
        page: int = 1,
        limit: int = 30,
        sort: SortOrder = SortOrder.PRICE_ASC,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
    ) -> list[Listing]:
        """
        Get listings from Portals marketplace.

        Args:
            gift_name: Filter by gift name
            model: Filter by model/tier
            page: Page number
            limit: Results per page
            sort: Sort order
            min_price: Minimum price filter
            max_price: Maximum price filter

        Returns:
            List of Listing objects
        """
        url = f"{self.BASE_URL}/gifts/search"

        payload: dict[str, Any] = {
            "page": page,
            "limit": min(limit, 30),
        }

        if gift_name:
            payload["name"] = gift_name.strip()

        if model:
            payload["model"] = model.strip()

        if min_price is not None:
            payload["minPrice"] = min_price

        if max_price is not None:
            payload["maxPrice"] = max_price

        # Add sort
        sort_mapping = {
            SortOrder.PRICE_ASC: "price_asc",
            SortOrder.PRICE_DESC: "price_desc",
            SortOrder.LATEST: "newest",
            SortOrder.RARITY: "rarity",
        }
        payload["sort"] = sort_mapping.get(sort, "price_asc")

        if self.auth:
            payload["initData"] = self.auth.init_data

        try:
            response = await self._request("POST", url, json=payload)
        except PortalsAPIError:
            # Try alternative endpoint format
            url = f"{self.BASE_URL}/market/gifts"
            response = await self._request("GET", url, params=payload)

        items = response.get("gifts", response.get("data", []))
        return [self._parse_listing(item) for item in items]

    async def stream_listings(
        self,
        gift_name: Optional[str] = None,
        model: Optional[str] = None,
        sort: SortOrder = SortOrder.PRICE_ASC,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        max_pages: Optional[int] = None,
    ) -> AsyncIterator[Listing]:
        """
        Stream listings with automatic pagination.

        Args:
            gift_name: Filter by gift name
            model: Filter by model
            sort: Sort order
            min_price: Minimum price filter
            max_price: Maximum price filter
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
                model=model,
                page=page,
                sort=sort,
                min_price=min_price,
                max_price=max_price,
            )

            if not listings:
                break

            for listing in listings:
                yield listing

            pages_fetched += 1
            page += 1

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
        url = f"{self.BASE_URL}/market/floors"

        params: dict[str, Any] = {}
        if gift_name:
            params["name"] = gift_name.strip()

        if self.auth:
            params["initData"] = self.auth.init_data

        try:
            response = await self._request("GET", url, params=params)
        except PortalsAPIError:
            # Try alternative endpoint
            url = f"{self.BASE_URL}/gifts/floors"
            response = await self._request("POST", url, json=params)

        floors = response.get("floors", response.get("data", []))
        results: list[FloorStats] = []

        for item in floors:
            results.append(
                FloorStats(
                    gift_name=item.get("name", ""),
                    model=item.get("model"),
                    floor_price=item.get("floorPrice") or item.get("floor_price"),
                    count=item.get("count", 0),
                    rarity=item.get("rarity"),
                    venue=Venue.PORTALS,
                    raw=item,
                )
            )

        return results

    async def get_gift_details(
        self,
        gift_id: str,
    ) -> Gift:
        """
        Get detailed information about a specific gift.

        Args:
            gift_id: Portals gift ID

        Returns:
            Gift object with full details
        """
        url = f"{self.BASE_URL}/gifts/{gift_id}"

        params = {}
        if self.auth:
            params["initData"] = self.auth.init_data

        response = await self._request("GET", url, params=params)
        return self._parse_gift(response)

    async def get_my_gifts(
        self,
        listed: bool = True,
        page: int = 1,
        limit: int = 30,
    ) -> list[Listing]:
        """
        Get user's own gifts (requires auth).

        Args:
            listed: True for listed for sale, False for in inventory
            page: Page number
            limit: Results per page

        Returns:
            List of user's Listing objects
        """
        if not self.auth:
            raise PortalsAPIError("Authentication required")

        url = f"{self.BASE_URL}/user/gifts"

        payload = {
            "page": page,
            "limit": min(limit, 30),
            "status": "listed" if listed else "inventory",
            "initData": self.auth.init_data,
        }

        response = await self._request("POST", url, json=payload)
        items = response.get("gifts", response.get("data", []))
        return [self._parse_listing(item) for item in items]

    async def get_balance(self) -> dict[str, Any]:
        """Get user balance (requires auth)."""
        if not self.auth:
            raise PortalsAPIError("Authentication required")

        url = f"{self.BASE_URL}/user/balance"

        payload = {
            "initData": self.auth.init_data,
        }

        return await self._request("POST", url, json=payload)

    async def buy_gift(
        self,
        gift_id: str,
        price: float,
    ) -> dict[str, Any]:
        """
        Buy a gift (requires auth).

        Args:
            gift_id: Gift ID to buy
            price: Price to pay

        Returns:
            API response
        """
        if not self.auth:
            raise PortalsAPIError("Authentication required")

        url = f"{self.BASE_URL}/gifts/buy"

        payload = {
            "giftId": gift_id,
            "price": float(price),
            "initData": self.auth.init_data,
        }

        return await self._request("POST", url, json=payload)

    async def list_for_sale(
        self,
        gift_id: str,
        price: float,
    ) -> dict[str, Any]:
        """
        List a gift for sale (requires auth).

        Args:
            gift_id: Gift ID to list
            price: Listing price

        Returns:
            API response
        """
        if not self.auth:
            raise PortalsAPIError("Authentication required")

        url = f"{self.BASE_URL}/gifts/list"

        payload = {
            "giftId": gift_id,
            "price": float(price),
            "initData": self.auth.init_data,
        }

        return await self._request("POST", url, json=payload)

    async def cancel_sale(
        self,
        gift_id: str,
    ) -> dict[str, Any]:
        """
        Cancel a sale listing (requires auth).

        Args:
            gift_id: Gift ID to cancel

        Returns:
            API response
        """
        if not self.auth:
            raise PortalsAPIError("Authentication required")

        url = f"{self.BASE_URL}/gifts/cancel"

        payload = {
            "giftId": gift_id,
            "initData": self.auth.init_data,
        }

        return await self._request("POST", url, json=payload)

    def _parse_listing(self, data: dict[str, Any]) -> Listing:
        """Parse a listing from API response."""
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

        # Parse listing time
        listing_time = None
        if data.get("listedAt") or data.get("listing_time"):
            ts = data.get("listedAt") or data.get("listing_time")
            try:
                if isinstance(ts, (int, float)):
                    listing_time = datetime.fromtimestamp(ts, tz=timezone.utc)
                else:
                    listing_time = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            except (ValueError, TypeError):
                pass

        return Listing(
            gift_id=str(data.get("id", data.get("gift_id", ""))),
            gift_num=int(data["number"]) if data.get("number") else None,
            gift_name=data.get("name", ""),
            model=traits[0].name if len(traits) > 0 and traits[0].trait_type == "model" else None,
            backdrop=traits[1].name if len(traits) > 1 and traits[1].trait_type == "backdrop" else None,
            symbol=traits[2].name if len(traits) > 2 and traits[2].trait_type == "symbol" else None,
            price_ton=data.get("price"),
            asset=Asset(data.get("asset", "TON")),
            seller=data.get("seller"),
            listing_time=listing_time,
            venue=Venue.PORTALS,
            traits=tuple(traits),
            raw=data,
        )

    def _parse_gift(self, data: dict[str, Any]) -> Gift:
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
            gift_id=str(data.get("id", data.get("gift_id", ""))),
            gift_num=int(data["number"]) if data.get("number") else None,
            name=data.get("name", ""),
            model=traits[0].name if len(traits) > 0 and traits[0].trait_type == "model" else None,
            backdrop=traits[1].name if len(traits) > 1 and traits[1].trait_type == "backdrop" else None,
            symbol=traits[2].name if len(traits) > 2 and traits[2].trait_type == "symbol" else None,
            price=data.get("price"),
            status=data.get("status", ""),
            seller=data.get("seller"),
            owner=data.get("owner"),
            traits=tuple(traits),
            venue=Venue.PORTALS,
            raw=data,
        )
