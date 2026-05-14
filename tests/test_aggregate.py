"""Tests for tg_gifts_sdk UnifiedClient."""

from __future__ import annotations

import pytest

from tg_gifts_sdk.auth import FragmentAuth, PortalsAuth, TonnelAuth
from tg_gifts_sdk.aggregate import UnifiedClient
from tg_gifts_sdk.config import ClientConfig, ProxyConfig
from tg_gifts_sdk.models import FloorStats, Listing, SortOrder, Venue


@pytest.fixture
def tonnel_auth() -> TonnelAuth:
    """Create Tonnel auth."""
    return TonnelAuth(init_data="user=123&auth=abc")


@pytest.fixture
def portals_auth() -> PortalsAuth:
    """Create Portals auth."""
    return PortalsAuth(init_data="user=456&auth=def")


@pytest.fixture
def fragment_auth() -> FragmentAuth:
    """Create Fragment auth."""
    return FragmentAuth(hash="fragment_hash")


class TestUnifiedClient:
    """Tests for UnifiedClient."""

    def test_client_creation(self) -> None:
        """Test client creation with all auths."""
        auths = UnifiedClient(
            tonnel_auth=TonnelAuth(init_data="test"),
            portals_auth=PortalsAuth(init_data="test"),
            fragment_auth=FragmentAuth(hash="test"),
        )
        assert auths.auth.tonnel is not None
        assert auths.auth.portals is not None
        assert auths.auth.fragment is not None

    def test_client_with_proxy(self) -> None:
        """Test client creation with proxy."""
        client = UnifiedClient(
            proxy="http://user:pass@host:8080",
        )
        assert client.config.proxy is not None
        assert client.config.proxy.url == "http://user:pass@host:8080"

    def test_client_with_config(self) -> None:
        """Test client creation with custom config."""
        config = ClientConfig(timeout=60.0)
        client = UnifiedClient(config=config)
        assert client.config.timeout == 60.0

    @pytest.mark.asyncio
    async def test_context_manager(self) -> None:
        """Test async context manager."""
        async with UnifiedClient() as client:
            assert client._tonnel is None  # No auth, no client
            assert client._portals is None
            assert client._fragment is None

    @pytest.mark.asyncio
    async def test_context_manager_with_auth(
        self,
        tonnel_auth: TonnelAuth,
    ) -> None:
        """Test context manager with auth."""
        async with UnifiedClient(tonnel_auth=tonnel_auth) as client:
            # Clients should be initialized when auth is provided
            assert client.has_tonnel

    def test_available_venues_empty(self) -> None:
        """Test available venues with no auth."""
        client = UnifiedClient()
        assert client.available_venues == []

    def test_available_venues_partial(self, tonnel_auth: TonnelAuth) -> None:
        """Test available venues with partial auth."""
        client = UnifiedClient(tonnel_auth=tonnel_auth)
        assert "tonnel" in client.available_venues
        assert "portals" not in client.available_venues
        assert "fragment" not in client.available_venues

    def test_has_auth_properties(
        self,
        tonnel_auth: TonnelAuth,
        portals_auth: PortalsAuth,
    ) -> None:
        """Test has_* properties."""
        client = UnifiedClient(
            tonnel_auth=tonnel_auth,
            portals_auth=portals_auth,
        )
        assert client.has_tonnel
        assert client.has_portals
        assert not client.has_fragment


class TestUnifiedClientMethods:
    """Tests for UnifiedClient methods (mocked)."""

    @pytest.mark.asyncio
    async def test_get_listings_empty(self) -> None:
        """Test get_listings with no clients."""
        client = UnifiedClient()
        results = await client.get_listings(gift_name="Plush Pepe")
        assert results == {}

    @pytest.mark.asyncio
    async def test_get_floor_stats_empty(self) -> None:
        """Test get_floor_stats with no clients."""
        client = UnifiedClient()
        results = await client.get_floor_stats("Plush Pepe")
        assert results == {}

    @pytest.mark.asyncio
    async def test_compare_prices_empty(self) -> None:
        """Test compare_prices with no clients."""
        client = UnifiedClient()
        results = await client.compare_prices("Plush Pepe")
        assert results == {}

    @pytest.mark.asyncio
    async def test_get_best_deal_no_results(self) -> None:
        """Test get_best_deal with no results."""
        client = UnifiedClient()
        result = await client.get_best_deal("Plush Pepe")
        assert result is None

    @pytest.mark.asyncio
    async def test_stream_listings_empty(self) -> None:
        """Test stream_listings with no clients."""
        client = UnifiedClient()
        listings = []
        async for listing in client.stream_listings(gift_name="Plush Pepe"):
            listings.append(listing)
        assert listings == []


class TestProxyConfig:
    """Tests for ProxyConfig."""

    def test_from_url(self) -> None:
        """Test creating from URL string."""
        proxy = ProxyConfig.from_url("http://user:pass@host:8080")
        assert proxy.url == "http://user:pass@host:8080"

    def test_to_proxy(self) -> None:
        """Test converting to proxy URL."""
        proxy = ProxyConfig.from_url("http://proxy:8080")
        assert proxy.to_proxy() == "http://proxy:8080"

    def test_to_proxy_empty(self) -> None:
        """Test converting empty proxy."""
        proxy = ProxyConfig()
        assert proxy.to_proxy() is None

    def test_from_dict(self) -> None:
        """Test creating from dictionary."""
        data = {"url": "http://proxy:8080"}
        proxy = ProxyConfig.from_dict(data)
        assert proxy.url == "http://proxy:8080"
