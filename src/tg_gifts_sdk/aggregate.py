"""
Unified client for tg-gifts-sdk.

Provides a single interface to access all supported marketplaces
(Tonnel, Portals, Fragment) with consistent data models.
"""

from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator, Optional

from tg_gifts_sdk.auth import (
    AuthManager,
    AuthBase,
    FragmentAuth,
    PortalsAuth,
    TonnelAuth,
)
from tg_gifts_sdk.config import ClientConfig, ProxyConfig
from tg_gifts_sdk.fragment import FragmentClient
from tg_gifts_sdk.models import (
    Asset,
    FloorStats,
    Listing,
    SortOrder,
    Venue,
)
from tg_gifts_sdk.portals import PortalsClient
from tg_gifts_sdk.tonnel import TonnelClient


class UnifiedClient:
    """
    Unified async client for accessing all Telegram gift marketplaces.

    Aggregates Tonnel, Portals, and Fragment clients behind a single
    interface with consistent data models.

    Example:
        async with UnifiedClient(
            tonnel_auth=TonnelAuth(init_data="..."),
            portals_auth=PortalsAuth(init_data="..."),
            proxy="http://user:pass@host:8080",
        ) as client:
            # Get floor stats from all venues
            floors = await client.get_floor_stats("Plush Pepe")

            # Stream listings across venues
            async for listing in client.stream_listings(gift_name="Plush Pepe"):
                print(f"{listing.venue}: {listing.price_ton} TON")

            # Get best deal across venues
            best_deal = await client.get_best_deal("Plush Pepe")
    """

    def __init__(
        self,
        tonnel_auth: Optional[TonnelAuth] = None,
        portals_auth: Optional[PortalsAuth] = None,
        fragment_auth: Optional[FragmentAuth] = None,
        proxy: Optional[str] = None,
        config: Optional[ClientConfig] = None,
    ) -> None:
        self.config = config or ClientConfig()

        # Set proxy if provided
        if proxy:
            self.config.proxy = ProxyConfig.from_url(proxy)

        # Initialize auth manager
        self.auth = AuthManager(
            tonnel=tonnel_auth,
            portals=portals_auth,
            fragment=fragment_auth,
        )

        # Initialize individual clients eagerly so has_* / available_venues work before __aenter__
        self._tonnel: Optional[TonnelClient] = (
            TonnelClient(auth=tonnel_auth, config=self.config) if tonnel_auth else None
        )
        self._portals: Optional[PortalsClient] = (
            PortalsClient(auth=portals_auth, config=self.config) if portals_auth else None
        )
        self._fragment: Optional[FragmentClient] = (
            FragmentClient(auth=fragment_auth, config=self.config) if fragment_auth else None
        )

    async def __aenter__(self) -> UnifiedClient:
        """Async context manager entry."""
        await self._init_clients()
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Async context manager exit."""
        await self._close_clients()

    async def _init_clients(self) -> None:
        """Initialize all client connections."""
        if self._tonnel:
            await self._tonnel.__aenter__()

        if self._portals:
            await self._portals.__aenter__()

        if self._fragment:
            await self._fragment.__aenter__()

    async def _close_clients(self) -> None:
        """Close all client connections."""
        if self._tonnel:
            await self._tonnel.__aexit__(None, None, None)
            self._tonnel = None

        if self._portals:
            await self._portals.__aexit__(None, None, None)
            self._portals = None

        if self._fragment:
            await self._fragment.__aexit__(None, None, None)
            self._fragment = None

    async def get_floor_stats(
        self,
        gift_name: str,
        model: Optional[str] = None,
        venues: Optional[list[str]] = None,
    ) -> dict[str, list[FloorStats]]:
        """
        Get floor price statistics across venues.

        Args:
            gift_name: Gift name to search for
            model: Optional model filter
            venues: List of venues to query (default: all available)

        Returns:
            Dictionary mapping venue name to list of FloorStats
        """
        venues = venues or ["tonnel", "portals", "fragment"]
        results: dict[str, list[FloorStats]] = {}

        tasks = []

        if "tonnel" in venues and self._tonnel:
            tasks.append(self._get_tonnel_floors(gift_name, model))
        if "portals" in venues and self._portals:
            tasks.append(self._get_portals_floors(gift_name))
        if "fragment" in venues and self._fragment:
            tasks.append(self._get_fragment_floors(gift_name))

        if not tasks:
            return results

        task_results = await asyncio.gather(*tasks, return_exceptions=True)

        if "tonnel" in venues and self._tonnel:
            try:
                results["tonnel"] = task_results[0] if not isinstance(task_results[0], Exception) else []
            except IndexError:
                results["tonnel"] = []

        idx = 1 if "tonnel" in venues else 0
        if "portals" in venues and self._portals:
            try:
                results["portals"] = task_results[idx] if not isinstance(task_results[idx], Exception) else []
            except IndexError:
                results["portals"] = []

        if "fragment" in venues and self._fragment:
            try:
                results["fragment"] = task_results[idx + 1] if not isinstance(task_results[idx + 1], Exception) else []
            except IndexError:
                results["fragment"] = []

        return results

    async def _get_tonnel_floors(
        self,
        gift_name: str,
        model: Optional[str] = None,
    ) -> list[FloorStats]:
        """Get floor stats from Tonnel."""
        if not self._tonnel:
            return []
        return await self._tonnel.get_floor_stats(gift_name, model)

    async def _get_portals_floors(
        self,
        gift_name: str,
    ) -> list[FloorStats]:
        """Get floor stats from Portals."""
        if not self._portals:
            return []
        return await self._portals.get_floor_stats(gift_name)

    async def _get_fragment_floors(
        self,
        gift_name: str,
    ) -> list[FloorStats]:
        """Get floor stats from Fragment."""
        if not self._fragment:
            return []
        return await self._fragment.get_floor_stats(gift_name)

    async def get_listings(
        self,
        gift_name: Optional[str] = None,
        model: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        venues: Optional[list[str]] = None,
        sort: SortOrder = SortOrder.PRICE_ASC,
    ) -> dict[str, list[Listing]]:
        """
        Get listings from multiple venues.

        Args:
            gift_name: Gift name to search for
            model: Optional model filter
            min_price: Minimum price filter
            max_price: Maximum price filter
            venues: List of venues to query
            sort: Sort order

        Returns:
            Dictionary mapping venue name to list of Listings
        """
        venues = venues or ["tonnel", "portals", "fragment"]
        results: dict[str, list[Listing]] = {}

        tasks = []

        if "tonnel" in venues and self._tonnel:
            tasks.append(
                self._tonnel.get_listings(
                    gift_name=gift_name,
                    model=model,
                    min_price=min_price,
                    max_price=max_price,
                    sort=sort,
                )
            )
        if "portals" in venues and self._portals:
            tasks.append(
                self._portals.get_listings(
                    gift_name=gift_name,
                    model=model,
                    min_price=min_price,
                    max_price=max_price,
                    sort=sort,
                )
            )
        if "fragment" in venues and self._fragment:
            tasks.append(
                self._fragment.get_listings(
                    gift_name=gift_name,
                    sort=sort,
                )
            )

        if not tasks:
            return results

        task_results = await asyncio.gather(*tasks, return_exceptions=True)

        idx = 0
        if "tonnel" in venues and self._tonnel:
            results["tonnel"] = (
                task_results[idx]
                if not isinstance(task_results[idx], Exception)
                else []
            )
            idx += 1

        if "portals" in venues and self._portals:
            results["portals"] = (
                task_results[idx]
                if not isinstance(task_results[idx], Exception)
                else []
            )
            idx += 1

        if "fragment" in venues and self._fragment:
            results["fragment"] = (
                task_results[idx]
                if not isinstance(task_results[idx], Exception)
                else []
            )

        return results

    async def stream_listings(
        self,
        gift_name: Optional[str] = None,
        model: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        venues: Optional[list[str]] = None,
        sort: SortOrder = SortOrder.PRICE_ASC,
        max_pages_per_venue: Optional[int] = None,
    ) -> AsyncIterator[Listing]:
        """
        Stream listings from multiple venues in parallel.

        Yields listings as they arrive, not grouped by venue.

        Args:
            gift_name: Gift name to search for
            model: Optional model filter
            min_price: Minimum price filter
            max_price: Maximum price filter
            venues: List of venues to query
            sort: Sort order
            max_pages_per_venue: Max pages per venue

        Yields:
            Listing objects from any venue
        """
        venues = venues or ["tonnel", "portals", "fragment"]

        async def stream_from_venue(
            venue: str,
        ) -> AsyncIterator[Listing]:
            """Stream listings from a single venue."""
            if venue == "tonnel" and self._tonnel:
                async for listing in self._tonnel.stream_listings(
                    gift_name=gift_name,
                    model=model,
                    min_price=min_price,
                    max_price=max_price,
                    sort=sort,
                    max_pages=max_pages_per_venue,
                ):
                    yield listing
            elif venue == "portals" and self._portals:
                async for listing in self._portals.stream_listings(
                    gift_name=gift_name,
                    model=model,
                    min_price=min_price,
                    max_price=max_price,
                    sort=sort,
                    max_pages=max_pages_per_venue,
                ):
                    yield listing
            elif venue == "fragment" and self._fragment:
                async for listing in self._fragment.stream_listings(
                    gift_name=gift_name,
                    sort=sort,
                    max_pages=max_pages_per_venue,
                ):
                    yield listing

        # Create tasks for each venue
        streams = [
            stream_from_venue(v)
            for v in venues
            if (v == "tonnel" and self._tonnel)
            or (v == "portals" and self._portals)
            or (v == "fragment" and self._fragment)
        ]

        if not streams:
            return

        # Merge streams
        queues: list[asyncio.Queue[Listing | None]] = []
        for stream in streams:
            queue: asyncio.Queue[Listing | None] = asyncio.Queue()
            queues.append(queue)

            async def consume(
                s: AsyncIterator[Listing],
                q: asyncio.Queue[Listing | None],
            ) -> None:
                try:
                    async for item in s:
                        await q.put(item)
                finally:
                    await q.put(None)

            asyncio.create_task(consume(stream, queue))

        # Yield items as they arrive
        active = len(queues)
        while active > 0:
            for queue in queues:
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=0.1)
                    if item is None:
                        active -= 1
                    else:
                        yield item
                except asyncio.TimeoutError:
                    pass

    async def get_best_deal(
        self,
        gift_name: str,
        model: Optional[str] = None,
        venues: Optional[list[str]] = None,
    ) -> Optional[Listing]:
        """
        Find the best deal (lowest price) across venues.

        Args:
            gift_name: Gift name to search for
            model: Optional model filter
            venues: Venues to search

        Returns:
            Listing with lowest price, or None if not found
        """
        listings_by_venue = await self.get_listings(
            gift_name=gift_name,
            model=model,
            venues=venues,
            sort=SortOrder.PRICE_ASC,
        )

        all_listings: list[Listing] = []
        for venue_listings in listings_by_venue.values():
            all_listings.extend(venue_listings)

        if not all_listings:
            return None

        # Sort by price and return lowest
        all_listings.sort(key=lambda x: x.price_ton or float("inf"))
        return all_listings[0]

    async def compare_prices(
        self,
        gift_name: str,
        model: Optional[str] = None,
        venues: Optional[list[str]] = None,
    ) -> dict[str, Optional[float]]:
        """
        Compare floor prices across venues.

        Args:
            gift_name: Gift name to compare
            model: Optional model filter
            venues: Venues to compare

        Returns:
            Dictionary mapping venue to floor price
        """
        floors = await self.get_floor_stats(gift_name, model, venues)

        result: dict[str, Optional[float]] = {}
        for venue, floor_stats in floors.items():
            if floor_stats:
                # Get lowest floor
                prices = [f.floor_price for f in floor_stats if f.floor_price]
                result[venue] = min(prices) if prices else None
            else:
                result[venue] = None

        return result

    @property
    def has_tonnel(self) -> bool:
        """Check if Tonnel client is available."""
        return self._tonnel is not None

    @property
    def has_portals(self) -> bool:
        """Check if Portals client is available."""
        return self._portals is not None

    @property
    def has_fragment(self) -> bool:
        """Check if Fragment client is available."""
        return self._fragment is not None

    @property
    def available_venues(self) -> list[str]:
        """Get list of available venues."""
        venues = []
        if self.has_tonnel:
            venues.append("tonnel")
        if self.has_portals:
            venues.append("portals")
        if self.has_fragment:
            venues.append("fragment")
        return venues
