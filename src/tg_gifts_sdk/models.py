"""
Data models for tg-gifts-sdk.

Provides unified dataclasses for listings, gifts, floor stats, and traits
across all supported marketplaces (Tonnel, Portals, Fragment).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class Venue(str, Enum):
    """Supported marketplace venues."""

    TONNEL = "tonnel"
    PORTALS = "portals"
    FRAGMENT = "fragment"


class Asset(str, Enum):
    """Supported payment assets."""

    TON = "TON"
    USDT = "USDT"
    TONNEL = "TONNEL"


class SortOrder(str, Enum):
    """Available sort options for listings."""

    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"
    LATEST = "latest"
    RARITY = "rarity"
    GIFT_ID_ASC = "gift_id_asc"
    GIFT_ID_DESC = "gift_id_desc"


@dataclass(frozen=True)
class Trait:
    """
    A single trait/attribute of a gift.

    Gifts have three main traits: model, backdrop, and symbol,
    each with a name and rarity percentage.
    """

    trait_type: str  # "model", "backdrop", "symbol"
    name: str
    rarity: Optional[float] = None  # percentage (e.g., 1.5 for 1.5%)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Trait:
        """Create Trait from a dictionary."""
        return cls(
            trait_type=data.get("type", data.get("trait_type", "")),
            name=data.get("name", ""),
            rarity=data.get("rarity"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "trait_type": self.trait_type,
            "name": self.name,
            "rarity": self.rarity,
        }


@dataclass(frozen=True)
class FloorStats:
    """
    Floor price statistics for a specific gift/model combination.

    Aggregates the lowest listing price and count across listings.
    """

    gift_name: str
    model: Optional[str] = None
    floor_price: Optional[float] = None
    count: int = 0
    rarity: Optional[float] = None
    venue: Venue = Venue.TONNEL
    raw: Optional[dict[str, Any]] = field(default_factory=dict)

    @property
    def display_name(self) -> str:
        """Human-readable display name."""
        if self.model:
            return f"{self.gift_name} {self.model}"
        return self.gift_name

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "gift_name": self.gift_name,
            "model": self.model,
            "floor_price": self.floor_price,
            "count": self.count,
            "rarity": self.rarity,
            "venue": self.venue.value,
        }


@dataclass(frozen=True)
class Listing:
    """
    A single marketplace listing for a gift.

    Unified representation across all venues with raw data preserved
    for advanced use cases.
    """

    gift_id: str  # Platform-specific gift ID
    gift_num: Optional[int] = None  # Telegram gift number
    gift_name: str = ""
    model: Optional[str] = None
    backdrop: Optional[str] = None
    symbol: Optional[str] = None
    price_ton: Optional[float] = None  # Price in TON
    asset: Asset = Asset.TON
    seller: Optional[str] = None
    listing_time: Optional[datetime] = None
    auction_end_time: Optional[datetime] = None
    is_auction: bool = False
    is_premarket: bool = False
    venue: Venue = Venue.TONNEL
    traits: tuple[Trait, ...] = field(default_factory=tuple)
    raw: Optional[dict[str, Any]] = field(default_factory=dict)

    @property
    def total_rarity(self) -> Optional[float]:
        """Sum of all trait rarities."""
        if not self.traits:
            return None
        rarities = [t.rarity for t in self.traits if t.rarity is not None]
        return sum(rarities) if rarities else None

    @property
    def display_name(self) -> str:
        """Full human-readable name with traits."""
        parts = [self.gift_name]
        if self.model:
            parts.append(self.model)
        if self.backdrop:
            parts.append(self.backdrop)
        if self.symbol:
            parts.append(self.symbol)
        return " ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "gift_id": self.gift_id,
            "gift_num": self.gift_num,
            "gift_name": self.gift_name,
            "model": self.model,
            "backdrop": self.backdrop,
            "symbol": self.symbol,
            "price_ton": self.price_ton,
            "asset": self.asset.value,
            "seller": self.seller,
            "listing_time": self.listing_time.isoformat() if self.listing_time else None,
            "auction_end_time": self.auction_end_time.isoformat() if self.auction_end_time else None,
            "is_auction": self.is_auction,
            "is_premarket": self.is_premarket,
            "venue": self.venue.value,
            "traits": [t.to_dict() for t in self.traits],
            "total_rarity": self.total_rarity,
        }


@dataclass(frozen=True)
class Gift:
    """
    A Telegram gift with full metadata.

    Represents the complete gift information including ownership.
    """

    gift_id: str
    gift_num: Optional[int] = None
    name: str = ""
    model: Optional[str] = None
    backdrop: Optional[str] = None
    symbol: Optional[str] = None
    price: Optional[float] = None
    status: str = ""
    asset: Asset = Asset.TON
    export_at: Optional[datetime] = None
    auction_id: Optional[str] = None
    is_premarket: bool = False
    is_mintable: bool = False
    seller: Optional[str] = None
    owner: Optional[str] = None
    traits: tuple[Trait, ...] = field(default_factory=tuple)
    venue: Venue = Venue.TONNEL
    raw: Optional[dict[str, Any]] = field(default_factory=dict)

    @property
    def display_name(self) -> str:
        """Full human-readable name."""
        parts = [self.name]
        if self.model:
            parts.append(self.model)
        if self.backdrop:
            parts.append(self.backdrop)
        if self.symbol:
            parts.append(self.symbol)
        return " ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "gift_id": self.gift_id,
            "gift_num": self.gift_num,
            "name": self.name,
            "model": self.model,
            "backdrop": self.backdrop,
            "symbol": self.symbol,
            "price": self.price,
            "status": self.status,
            "asset": self.asset.value,
            "export_at": self.export_at.isoformat() if self.export_at else None,
            "auction_id": self.auction_id,
            "is_premarket": self.is_premarket,
            "is_mintable": self.is_mintable,
            "seller": self.seller,
            "owner": self.owner,
            "traits": [t.to_dict() for t in self.traits],
            "venue": self.venue.value,
        }


@dataclass
class UserBalance:
    """User balance information."""

    ton: float = 0.0
    ton_in_orders: float = 0.0
    usdt: float = 0.0
    tonnel: float = 0.0
    memo: Optional[str] = None
    raw: Optional[dict[str, Any]] = field(default_factory=dict)


# Parsing utilities


def parse_tonnel_title(text: str) -> str:
    """
    Convert gift name to Tonnel title format.

    Capitalizes first letter of each word, except for short
    connector words (in, the, of, and, a, an) that are not
    the first word of the entire string. Hyphenated parts are
    treated as separate words but connectors stay lowercase.
    Example: "plush pepe" -> "Plush Pepe"
    Example: "jack-in-the-box" -> "Jack-in-the-Box"
    """
    no_cap = {"in", "the", "of", "and", "a", "an", "for", "to", "on", "at", "by"}
    # Split into tokens by spaces AND hyphens, but remember separators
    parts = re.split(r"(-|\s+)", text)
    result = []
    first_word = True
    for part in parts:
        if part in ("-", "") or part.isspace():
            result.append(part)
        else:
            if first_word:
                result.append(part[0].upper() + part[1:])
                first_word = False
            elif part.lower() in no_cap:
                result.append(part.lower())
            else:
                result.append(part[0].upper() + part[1:])
    return "".join(result)


def parse_rarity(text: str) -> tuple[str, Optional[float]]:
    """
    Parse rarity from trait text.

    Extracts percentage from format like "Wizard (1.5%)"
    Returns (name, rarity) tuple.
    """
    match = re.match(r"^(.*?)\s*\(?([\d.]+)%?\)?$", text.strip())
    if match:
        name, rarity_str = match.groups()
        return name.strip(), float(rarity_str)
    return text.strip(), None


def nano_to_ton(nano: int) -> float:
    """Convert nanotons to TON."""
    return nano / 1_000_000_000


def ton_to_nano(ton: float) -> int:
    """Convert TON to nanotons."""
    return int(ton * 1_000_000_000)
