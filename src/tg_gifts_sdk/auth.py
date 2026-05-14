"""
Authentication abstractions for tg-gifts-sdk.

Provides pluggable auth classes for each marketplace platform,
supporting init_data (Telegram WebApp) authentication.
"""

from __future__ import annotations

import json
import urllib.parse
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class AuthBase(ABC):
    """
    Abstract base class for marketplace authentication.

    Subclasses implement platform-specific auth extraction and validation.
    """

    init_data: str = ""
    extra_headers: dict[str, str] = field(default_factory=dict)

    @abstractmethod
    def get_headers(self) -> dict[str, str]:
        """Get headers to include with API requests."""
        ...

    @abstractmethod
    def get_user_id(self) -> Optional[int]:
        """Extract user ID from init data."""
        ...

    def get_init_data(self) -> str:
        """Get the raw init data string."""
        return self.init_data


@dataclass
class TonnelAuth(AuthBase):
    """
    Authentication for Tonnel Marketplace.

    Requires Telegram WebApp init_data from market.tonnel.network.
    Get it from Local Storage -> web-initData.
    """

    init_data: str = ""

    def get_headers(self) -> dict[str, str]:
        """Get Tonnel-specific headers."""
        headers = {
            "authority": "gifts2.tonnel.network",
            "origin": "https://market.tonnel.network",
            "referer": "https://market.tonnel.network/",
            "content-type": "application/json",
        }
        headers.update(self.extra_headers)
        return headers

    def get_user_id(self) -> Optional[int]:
        """Extract user ID from Tonnel init_data."""
        if not self.init_data:
            return None
        try:
            parsed = urllib.parse.parse_qs(self.init_data)
            user_json = parsed.get("user", ["{}"])[0]
            user_data = json.loads(urllib.parse.unquote(user_json))
            return user_data.get("id")
        except (json.JSONDecodeError, KeyError, IndexError):
            return None


@dataclass
class PortalsAuth(AuthBase):
    """
    Authentication for Portals Marketplace.

    Requires Telegram WebApp init_data from portals-market.com or @portals bot.
    """

    init_data: str = ""

    def get_headers(self) -> dict[str, str]:
        """Get Portals-specific headers."""
        headers = {
            "authority": "portals-market.com",
            "origin": "https://portals-market.com",
            "referer": "https://portals-market.com/",
            "content-type": "application/json",
        }
        headers.update(self.extra_headers)
        return headers

    def get_user_id(self) -> Optional[int]:
        """Extract user ID from Portals init_data."""
        if not self.init_data:
            return None
        try:
            parsed = urllib.parse.parse_qs(self.init_data)
            user_json = parsed.get("user", ["{}"])[0]
            user_data = json.loads(urllib.parse.unquote(user_json))
            return user_data.get("id")
        except (json.JSONDecodeError, KeyError, IndexError):
            return None


@dataclass
class FragmentAuth(AuthBase):
    """
    Authentication for Fragment.com.

    Fragment uses username/password or Telegram session authentication.
    For API access, you typically need the hash parameter from cookies.
    """

    init_data: str = ""
    hash: str = ""

    def get_headers(self) -> dict[str, str]:
        """Get Fragment-specific headers."""
        headers = {
            "authority": "fragment.com",
            "origin": "https://fragment.com",
            "referer": "https://fragment.com/",
        }
        headers.update(self.extra_headers)
        return headers

    def get_hash(self) -> str:
        """Get the hash parameter for Fragment API requests."""
        return self.hash

    def get_user_id(self) -> Optional[int]:
        """Extract user ID from Fragment init_data."""
        if not self.init_data:
            return None
        try:
            parsed = urllib.parse.parse_qs(self.init_data)
            user_json = parsed.get("user", ["{}"])[0]
            user_data = json.loads(urllib.parse.unquote(user_json))
            return user_data.get("id")
        except (json.JSONDecodeError, KeyError, IndexError):
            return None


@dataclass
class AuthManager:
    """
    Manages multiple auth instances for the unified client.

    Allows runtime credential rotation and fallback strategies.
    """

    tonnel: Optional[TonnelAuth] = None
    portals: Optional[PortalsAuth] = None
    fragment: Optional[FragmentAuth] = None

    def get_auth(self, venue: str) -> Optional[AuthBase]:
        """Get auth for a specific venue."""
        if venue == "tonnel" and self.tonnel:
            return self.tonnel
        elif venue == "portals" and self.portals:
            return self.portals
        elif venue == "fragment" and self.fragment:
            return self.fragment
        return None

    def has_auth(self, venue: str) -> bool:
        """Check if auth exists for a venue."""
        return self.get_auth(venue) is not None

    def update_auth(self, venue: str, auth: AuthBase) -> None:
        """Update auth for a specific venue."""
        if venue == "tonnel":
            self.tonnel = auth
        elif venue == "portals":
            self.portals = auth
        elif venue == "fragment":
            self.fragment = auth
