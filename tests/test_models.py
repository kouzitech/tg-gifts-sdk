"""Tests for tg_gifts_sdk models."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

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


class TestTrait:
    """Tests for Trait dataclass."""

    def test_trait_creation(self) -> None:
        """Test basic trait creation."""
        trait = Trait(trait_type="model", name="Wizard", rarity=1.5)
        assert trait.trait_type == "model"
        assert trait.name == "Wizard"
        assert trait.rarity == 1.5

    def test_trait_from_dict(self) -> None:
        """Test trait creation from dictionary."""
        data = {"type": "backdrop", "name": "Onyx Black", "rarity": 2.0}
        trait = Trait.from_dict(data)
        assert trait.trait_type == "backdrop"
        assert trait.name == "Onyx Black"
        assert trait.rarity == 2.0

    def test_trait_to_dict(self) -> None:
        """Test trait serialization."""
        trait = Trait(trait_type="symbol", name="Illuminati", rarity=0.5)
        result = trait.to_dict()
        assert result["trait_type"] == "symbol"
        assert result["name"] == "Illuminati"
        assert result["rarity"] == 0.5


class TestListing:
    """Tests for Listing dataclass."""

    def test_listing_creation(self) -> None:
        """Test basic listing creation."""
        listing = Listing(
            gift_id="123",
            gift_name="Plush Pepe",
            model="Wizard",
            price_ton=100.5,
            venue=Venue.TONNEL,
        )
        assert listing.gift_id == "123"
        assert listing.gift_name == "Plush Pepe"
        assert listing.price_ton == 100.5
        assert listing.venue == Venue.TONNEL

    def test_listing_total_rarity(self) -> None:
        """Test total rarity calculation."""
        traits = (
            Trait(trait_type="model", name="Wizard", rarity=1.5),
            Trait(trait_type="backdrop", name="Onyx", rarity=2.0),
            Trait(trait_type="symbol", name="Illuminati", rarity=0.5),
        )
        listing = Listing(gift_id="1", gift_name="Test", traits=traits)
        assert listing.total_rarity == 4.0

    def test_listing_display_name(self) -> None:
        """Test display name generation."""
        listing = Listing(
            gift_id="1",
            gift_name="Plush Pepe",
            model="Wizard",
            backdrop="Onyx Black",
        )
        assert listing.display_name == "Plush Pepe Wizard Onyx Black"

    def test_listing_immutability(self) -> None:
        """Test that listing is frozen/immutable."""
        listing = Listing(gift_id="1", gift_name="Test")
        with pytest.raises(AttributeError):
            listing.gift_id = "2"  # type: ignore


class TestFloorStats:
    """Tests for FloorStats dataclass."""

    def test_floor_stats_creation(self) -> None:
        """Test floor stats creation."""
        stats = FloorStats(
            gift_name="Plush Pepe",
            model="Wizard",
            floor_price=50.0,
            count=100,
            rarity=1.5,
        )
        assert stats.gift_name == "Plush Pepe"
        assert stats.floor_price == 50.0
        assert stats.count == 100

    def test_floor_stats_display_name(self) -> None:
        """Test display name with and without model."""
        stats1 = FloorStats(gift_name="Plush Pepe")
        assert stats1.display_name == "Plush Pepe"

        stats2 = FloorStats(gift_name="Plush Pepe", model="Wizard (1.5%)")
        assert stats2.display_name == "Plush Pepe Wizard (1.5%)"


class TestGift:
    """Tests for Gift dataclass."""

    def test_gift_creation(self) -> None:
        """Test gift creation."""
        gift = Gift(
            gift_id="123",
            gift_num=456,
            name="Plush Pepe",
            model="Wizard",
        )
        assert gift.gift_id == "123"
        assert gift.gift_num == 456
        assert gift.name == "Plush Pepe"


class TestEnums:
    """Tests for enum types."""

    def test_venue_values(self) -> None:
        """Test Venue enum values."""
        assert Venue.TONNEL.value == "tonnel"
        assert Venue.PORTALS.value == "portals"
        assert Venue.FRAGMENT.value == "fragment"

    def test_asset_values(self) -> None:
        """Test Asset enum values."""
        assert Asset.TON.value == "TON"
        assert Asset.USDT.value == "USDT"
        assert Asset.TONNEL.value == "TONNEL"

    def test_sort_order_values(self) -> None:
        """Test SortOrder enum values."""
        assert SortOrder.PRICE_ASC.value == "price_asc"
        assert SortOrder.PRICE_DESC.value == "price_desc"
        assert SortOrder.LATEST.value == "latest"


class TestParsing:
    """Tests for parsing utilities."""

    def test_parse_tonnel_title(self) -> None:
        """Test Tonnel title parsing."""
        assert parse_tonnel_title("plush pepe") == "Plush Pepe"
        assert parse_tonnel_title("toy bear") == "Toy Bear"
        assert parse_tonnel_title("ice cream") == "Ice Cream"
        assert parse_tonnel_title("jack-in-the-box") == "Jack-in-the-Box"

    def test_parse_rarity_with_percent(self) -> None:
        """Test rarity parsing with percentage."""
        name, rarity = parse_rarity("Wizard (1.5%)")
        assert name == "Wizard"
        assert rarity == 1.5

    def test_parse_rarity_without_percent(self) -> None:
        """Test rarity parsing without percentage."""
        name, rarity = parse_rarity("Wizard")
        assert name == "Wizard"
        assert rarity is None

    def test_nano_to_ton(self) -> None:
        """Test nanotons to TON conversion."""
        assert nano_to_ton(1_000_000_000) == 1.0
        assert nano_to_ton(500_000_000) == 0.5
        assert nano_to_ton(1_500_000_000) == 1.5

    def test_ton_to_nano(self) -> None:
        """Test TON to nanotons conversion."""
        assert ton_to_nano(1.0) == 1_000_000_000
        assert ton_to_nano(0.5) == 500_000_000
        assert ton_to_nano(1.5) == 1_500_000_000
