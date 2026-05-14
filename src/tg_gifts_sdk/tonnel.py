"""
Tonnel Marketplace async client.

Provides async access to Tonnel's gift marketplace API including
listings, floor stats, gift details, and authenticated operations.
"""

from __future__ import annotations

import json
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

from tg_gifts_sdk.auth import TonnelAuth
from tg_gifts_sdk.config import ClientConfig, RateLimiter
from tg_gifts_sdk.models import (
    Asset,
    FloorStats,
    Gift,
    Listing,
    SortOrder,
    Trait,
    Venue,
    nano_to_ton,
    parse_rarity,
    parse_tonnel_title,
)


class TonnelAPIError(Exception):
    """Base exception for Tonnel API errors."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class TonnelRateLimitError(TonnelAPIError):
    """Raised when rate limited or CloudFlare blocked."""

    pass


class TonnelClient:
    """
    Async client for Tonnel Marketplace API.

    Handles listings, floor stats, gift details, and authenticated
    operations like buying, selling, and auctions.

    Example:
        async with TonnelClient() as client:
            listings = await client.get_listings(gift_name="Plush Pepe")
            async for listing in client.stream_listings(gift_name="Plush Pepe"):
                print(listing.price_ton)
    """

    BASE_URL = "https://gifts2.tonnel.network"
    API_URL = "https://gifts.coffin.meme"

    def __init__(
        self,
        auth: Optional[TonnelAuth] = None,
        config: Optional[ClientConfig] = None,
    ) -> None:
        self.auth = auth
        self.config = config or ClientConfig()
        self._client: Optional[httpx.AsyncClient] = None
        self._rate_limiter: RateLimiter = RateLimiter(
            self.config.get_rate_limit("tonnel")
        )

    async def __aenter__(self) -> TonnelClient:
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
            "authority": "gifts2.tonnel.network",
            "accept": "*/*",
            "accept-language": "en-US,en;q=0.9",
            "content-type": "application/json",
            "origin": "https://market.tonnel.network",
            "referer": "https://market.tonnel.network/",
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-site",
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

        try:
            async for attempt in retry:
                with attempt:
                    response = await _do_request()
                    if response.status_code in (403, 429):
                        raise httpx.HTTPStatusError(
                            "Rate limited or blocked",
                            request=response.request,
                            response=response,
                        )
                    response.raise_for_status()
                    return response
        except httpx.HTTPStatusError as e:
            if e.response.status_code in (403, 429):
                raise TonnelRateLimitError(
                    f"Tonnel blocked (status {e.response.status_code})",
                    status_code=e.response.status_code,
                ) from e
            raise TonnelAPIError(
                f"Request failed: {e}",
                status_code=e.response.status_code,
            ) from e
        except httpx.HTTPError as e:
            raise TonnelAPIError(f"Request error: {e}") from e

        return response.json()  # type: ignore[return-value]

    async def get_listings(
        self,
        gift_name: Optional[str] = None,
        model: Optional[str] = None,
        backdrop: Optional[str] = None,
        symbol: Optional[str] = None,
        gift_num: Optional[int] = None,
        page: int = 1,
        limit: int = 30,
        sort: SortOrder = SortOrder.PRICE_ASC,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        asset: Asset = Asset.TON,
        premarket: bool = False,
        mintable: bool = False,
    ) -> list[Listing]:
        """
        Get listings from Tonnel marketplace.

        Args:
            gift_name: Filter by gift name (e.g., "Plush Pepe")
            model: Filter by model/tier (e.g., "Wizard (1.5%)")
            backdrop: Filter by backdrop
            symbol: Filter by symbol
            gift_num: Filter by Telegram gift number
            page: Page number (1-indexed)
            limit: Results per page (max 30)
            sort: Sort order
            min_price: Minimum price filter
            max_price: Maximum price filter
            asset: Payment asset (TON, USDT, TONNEL)
            premarket: Show only premarket gifts
            mintable: Show only mintable gifts

        Returns:
            List of Listing objects
        """
        url = f"{self.BASE_URL}/api/pageGifts"

        # Build filter
        filter_dict: dict[str, Any] = {
            "price": {"$exists": True},
            "buyer": {"$exists": False},
            "asset": asset.value,
        }

        if premarket:
            filter_dict["premarket"] = True
        if mintable:
            now_iso = datetime.now(timezone.utc).isoformat(
                timespec="milliseconds"
            ).replace("+00:00", "Z")
            filter_dict["export_at"] = {"$lt": now_iso}

        if not (premarket or mintable):
            filter_dict["refunded"] = {"$ne": True}
            filter_dict["export_at"] = {"$exists": True}

        if gift_name:
            filter_dict["gift_name"] = parse_tonnel_title(gift_name.strip())

        if model:
            if "(" not in model:
                filter_dict["model"] = {
                    "$regex": f"^{parse_tonnel_title(model.strip())} \\("
                }
            else:
                filter_dict["model"] = parse_tonnel_title(model.strip())

        if backdrop:
            if "(" not in backdrop:
                filter_dict["backdrop"] = {
                    "$regex": f"^{parse_tonnel_title(backdrop.strip())} \\("
                }
            else:
                filter_dict["backdrop"] = parse_tonnel_title(backdrop.strip())

        if symbol:
            if "(" not in symbol:
                filter_dict["symbol"] = {
                    "$regex": f"^{parse_tonnel_title(symbol.strip())} \\("
                }
            else:
                filter_dict["symbol"] = parse_tonnel_title(symbol.strip())

        if gift_num is not None:
            filter_dict["gift_num"] = str(gift_num)

        # Build sort
        sorts = {
            SortOrder.PRICE_ASC: {"price": 1, "gift_id": -1},
            SortOrder.PRICE_DESC: {"price": -1, "gift_id": -1},
            SortOrder.LATEST: {"message_post_time": -1, "gift_id": -1},
            SortOrder.RARITY: {"rarity": -1, "gift_id": -1},
            SortOrder.GIFT_ID_ASC: {"gift_num": 1, "gift_id": -1},
            SortOrder.GIFT_ID_DESC: {"gift_num": -1, "gift_id": -1},
        }

        # Price range
        if min_price is not None or max_price is not None:
            price_range = [min_price or 0, max_price or 0]
        else:
            price_range = 0

        payload = {
            "filter": json.dumps(filter_dict),
            "limit": min(limit, 30),
            "page": page,
            "sort": json.dumps(sorts.get(sort, sorts[SortOrder.PRICE_ASC])),
            "ref": 0,
            "user_auth": self.auth.init_data if self.auth else "",
            "price_range": price_range,
        }

        response = await self._request("POST", url, json=payload)
        return [self._parse_listing(item) for item in response]

    async def stream_listings(
        self,
        gift_name: Optional[str] = None,
        model: Optional[str] = None,
        backdrop: Optional[str] = None,
        symbol: Optional[str] = None,
        gift_num: Optional[int] = None,
        sort: SortOrder = SortOrder.PRICE_ASC,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        asset: Asset = Asset.TON,
        max_pages: Optional[int] = None,
    ) -> AsyncIterator[Listing]:
        """
        Stream listings with automatic pagination.

        Args:
            gift_name: Filter by gift name
            model: Filter by model
            backdrop: Filter by backdrop
            symbol: Filter by symbol
            gift_num: Filter by gift number
            sort: Sort order
            min_price: Minimum price filter
            max_price: Maximum price filter
            asset: Payment asset
            max_pages: Maximum pages to fetch (None for all)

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
                backdrop=backdrop,
                symbol=symbol,
                gift_num=gift_num,
                page=page,
                sort=sort,
                min_price=min_price,
                max_price=max_price,
                asset=asset,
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
        model: Optional[str] = None,
    ) -> list[FloorStats]:
        """
        Get floor price statistics.

        Args:
            gift_name: Filter by gift name
            model: Filter by model

        Returns:
            List of FloorStats
        """
        if not self.auth:
            raise TonnelAPIError("Authentication required for floor stats")

        url = f"{self.BASE_URL}/api/filterStats"

        payload = {
            "authData": self.auth.init_data,
        }

        response = await self._request("POST", url, json=payload)

        if not isinstance(response, dict):
            return []

        data = response.get("data", {})
        results: list[FloorStats] = []

        for key, value in data.items():
            if not isinstance(value, dict):
                continue

            # Parse gift_name_model format
            try:
                gift_name_part, model_part = key.split("_", 1)
            except ValueError:
                gift_name_part = key
                model_part = ""

            # Apply filters
            if gift_name and gift_name_part.lower() != gift_name.lower():
                continue

            model_name, rarity = parse_rarity(model_part)

            if model and model_name.lower() != model.lower():
                continue

            results.append(
                FloorStats(
                    gift_name=gift_name_part.strip(),
                    model=model_name or None,
                    floor_price=value.get("floorPrice"),
                    count=value.get("howMany", 0),
                    rarity=rarity,
                    venue=Venue.TONNEL,
                    raw=value,
                )
            )

        return results

    async def get_gift_details(
        self,
        gift_id: int,
    ) -> Gift:
        """
        Get detailed information about a specific gift.

        Args:
            gift_id: Tonnel gift ID

        Returns:
            Gift object with full details
        """
        if not self.auth:
            raise TonnelAPIError("Authentication required for gift details")

        url = f"{self.BASE_URL}/api/giftData/{gift_id}"

        payload = {
            "authData": self.auth.init_data,
            "ref": "",
        }

        response = await self._request("POST", url, json=payload)
        return self._parse_gift(response)

    async def get_my_listings(
        self,
        listed: bool = True,
        page: int = 1,
        limit: int = 30,
    ) -> list[Listing]:
        """
        Get user's own listings (requires auth).

        Args:
            listed: True for listed for sale, False for in inventory
            page: Page number
            limit: Results per page

        Returns:
            List of user's Listing objects
        """
        if not self.auth:
            raise TonnelAPIError("Authentication required")

        url = f"{self.BASE_URL}/api/pageGifts"

        user_id = self.auth.get_user_id()
        if not user_id:
            raise TonnelAPIError("Could not extract user ID from auth")

        if listed:
            sort_value = {"message_post_time": -1, "gift_id": -1}
            filter_dict = {
                "seller": user_id,
                "buyer": {"$exists": False},
                "$or": [
                    {"price": {"$exists": True}},
                    {"auction_id": {"$exists": True}},
                ],
            }
        else:
            sort_value = {"gift_num": 1, "gift_id": -1}
            filter_dict = {
                "seller": user_id,
                "buyer": {"$exists": False},
                "refunded": {"$ne": True},
                "price": {"$exists": False},
            }

        payload = {
            "filter": json.dumps(filter_dict),
            "limit": min(limit, 30),
            "page": page,
            "sort": json.dumps(sort_value),
            "ref": 0,
            "user_auth": self.auth.init_data,
        }

        response = await self._request("POST", url, json=payload)
        return [self._parse_listing(item) for item in response]

    async def get_balance(self) -> dict[str, Any]:
        """Get user balance information (requires auth)."""
        if not self.auth:
            raise TonnelAPIError("Authentication required")

        url = f"{self.BASE_URL}/api/balance/info"

        payload = {
            "authData": self.auth.init_data,
        }

        return await self._request("POST", url, json=payload)

    async def buy_gift(
        self,
        gift_id: int,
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
            raise TonnelAPIError("Authentication required")

        url = f"{self.API_URL}/api/buyGift/{gift_id}"

        payload = {
            "authData": self.auth.init_data,
            "asset": "TON",
            "price": float(price),
        }

        return await self._request("POST", url, json=payload)

    async def list_for_sale(
        self,
        gift_id: int,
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
            raise TonnelAPIError("Authentication required")

        url = f"{self.API_URL}/api/listForSale"

        payload = {
            "authData": self.auth.init_data,
            "gift_id": gift_id,
            "price": price,
            "asset": "TON",
        }

        return await self._request("POST", url, json=payload)

    async def cancel_sale(
        self,
        gift_id: int,
    ) -> dict[str, Any]:
        """
        Cancel a sale listing (requires auth).

        Args:
            gift_id: Gift ID to cancel

        Returns:
            API response
        """
        if not self.auth:
            raise TonnelAPIError("Authentication required")

        url = f"{self.API_URL}/api/cancelSale"

        payload = {
            "authData": self.auth.init_data,
            "gift_id": gift_id,
        }

        return await self._request("POST", url, json=payload)

    def _parse_listing(self, data: dict[str, Any]) -> Listing:
        """Parse a listing from API response."""
        # Extract traits
        traits: list[Trait] = []

        model = data.get("model", "")
        backdrop = data.get("backdrop", "")
        symbol = data.get("symbol", "")

        if model:
            model_name, rarity = parse_rarity(model)
            traits.append(
                Trait(trait_type="model", name=model_name, rarity=rarity)
            )

        if backdrop:
            backdrop_name, rarity = parse_rarity(backdrop)
            traits.append(
                Trait(trait_type="backdrop", name=backdrop_name, rarity=rarity)
            )

        if symbol:
            symbol_name, rarity = parse_rarity(symbol)
            traits.append(
                Trait(trait_type="symbol", name=symbol_name, rarity=rarity)
            )

        # Parse listing time
        listing_time = None
        if data.get("message_post_time"):
            try:
                ts = data["message_post_time"]
                if isinstance(ts, (int, float)):
                    listing_time = datetime.fromtimestamp(ts, tz=timezone.utc)
                else:
                    listing_time = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            except (ValueError, TypeError):
                pass

        # Parse auction end time
        auction_end_time = None
        if data.get("auctionEndTime"):
            try:
                auction_end_time = datetime.fromisoformat(
                    data["auctionEndTime"].replace("Z", "+00:00")
                )
            except (ValueError, TypeError):
                pass

        # Parse price
        price_ton = data.get("price")
        if isinstance(price_ton, (int, float)):
            # API returns price in nanos
            if price_ton > 1000000000:  # Likely in nanoTON
                price_ton = nano_to_ton(price_ton)
        elif price_ton is None and data.get("bidHistory"):
            bids = data.get("bidHistory", [])
            if bids and len(bids) > 0:
                price_ton = bids[0].get("amount")

        return Listing(
            gift_id=str(data.get("gift_id", "")),
            gift_num=int(data["gift_num"]) if data.get("gift_num") else None,
            gift_name=data.get("gift_name", ""),
            model=traits[0].name if len(traits) > 0 and traits[0].trait_type == "model" else None,
            backdrop=traits[1].name if len(traits) > 1 and traits[1].trait_type == "backdrop" else None,
            symbol=traits[2].name if len(traits) > 2 and traits[2].trait_type == "symbol" else None,
            price_ton=price_ton,
            asset=Asset(data.get("asset", "TON")),
            seller=data.get("seller"),
            listing_time=listing_time,
            auction_end_time=auction_end_time,
            is_auction=bool(data.get("auction_id")),
            is_premarket=data.get("premarket", False),
            venue=Venue.TONNEL,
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
            model_name, rarity = parse_rarity(model)
            traits.append(
                Trait(trait_type="model", name=model_name, rarity=rarity)
            )

        if backdrop:
            backdrop_name, rarity = parse_rarity(backdrop)
            traits.append(
                Trait(trait_type="backdrop", name=backdrop_name, rarity=rarity)
            )

        if symbol:
            symbol_name, rarity = parse_rarity(symbol)
            traits.append(
                Trait(trait_type="symbol", name=symbol_name, rarity=rarity)
            )

        # Parse export time
        export_at = None
        if data.get("export_at"):
            try:
                export_at = datetime.fromisoformat(
                    data["export_at"].replace("Z", "+00:00")
                )
            except (ValueError, TypeError):
                pass

        return Gift(
            gift_id=str(data.get("gift_id", "")),
            gift_num=int(data["gift_num"]) if data.get("gift_num") else None,
            name=data.get("name", data.get("gift_name", "")),
            model=traits[0].name if len(traits) > 0 and traits[0].trait_type == "model" else None,
            backdrop=traits[1].name if len(traits) > 1 and traits[1].trait_type == "backdrop" else None,
            symbol=traits[2].name if len(traits) > 2 and traits[2].trait_type == "symbol" else None,
            price=data.get("price"),
            status=data.get("status", ""),
            asset=Asset(data.get("asset", "TON")),
            export_at=export_at,
            auction_id=data.get("auction_id"),
            is_premarket=data.get("premarket", False),
            seller=data.get("seller"),
            owner=data.get("owner"),
            traits=tuple(traits),
            venue=Venue.TONNEL,
            raw=data,
        )
