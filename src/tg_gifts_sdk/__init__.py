"""
tg-gifts-sdk: Unified async Python SDK for Telegram Gifts Marketplaces.

A comprehensive async SDK for accessing Telegram gift marketplaces including
Tonnel, Portals, and Fragment with unified data models and consistent APIs.

Example:
    from tg_gifts_sdk import UnifiedClient, TonnelAuth

    async with UnifiedClient(
        tonnel_auth=TonnelAuth(init_data="..."),
        proxy="http://user:pass@host:8080",
    ) as client:
        floors = await client.get_floor_stats("Plush Pepe")
        async for listing in client.stream_listings(gift_name="Plush Pepe"):
            print(f"{listing.venue}: {listing.price_ton} TON")

For more examples and documentation, see the GitHub repository.
"""

from __future__ import annotations

__version__ = "0.1.0"
__author__ = "tg-gifts-sdk contributors"
__license__ = "Apache-2.0"

# Models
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
    ton_to_nano,
)

# Auth
from tg_gifts_sdk.auth import (
    AuthBase,
    AuthManager,
    FragmentAuth,
    PortalsAuth,
    TonnelAuth,
)

# Config
from tg_gifts_sdk.config import (
    ClientConfig,
    ProxyConfig,
    RateLimitConfig,
    RateLimiter,
    RetryConfig,
    DEFAULT_CONFIG,
)

# Clients
from tg_gifts_sdk.tonnel import TonnelClient, TonnelAPIError, TonnelRateLimitError
from tg_gifts_sdk.portals import PortalsClient, PortalsAPIError, PortalsRateLimitError
from tg_gifts_sdk.fragment import FragmentClient, FragmentAPIError, FragmentRateLimitError
from tg_gifts_sdk.aggregate import UnifiedClient

__all__ = [
    # Version
    "__version__",
    # Models
    "Asset",
    "FloorStats",
    "Gift",
    "Listing",
    "SortOrder",
    "Trait",
    "Venue",
    "nano_to_ton",
    "parse_rarity",
    "parse_tonnel_title",
    "ton_to_nano",
    # Auth
    "AuthBase",
    "AuthManager",
    "FragmentAuth",
    "PortalsAuth",
    "TonnelAuth",
    # Config
    "ClientConfig",
    "ProxyConfig",
    "RateLimitConfig",
    "RateLimiter",
    "RetryConfig",
    "DEFAULT_CONFIG",
    # Clients
    "TonnelClient",
    "TonnelAPIError",
    "TonnelRateLimitError",
    "PortalsClient",
    "PortalsAPIError",
    "PortalsRateLimitError",
    "FragmentClient",
    "FragmentAPIError",
    "FragmentRateLimitError",
    "UnifiedClient",
]
