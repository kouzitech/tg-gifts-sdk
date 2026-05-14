#!/usr/bin/env python3
"""
Example: Find deals across Telegram gift marketplaces.

This example demonstrates how to use tg-gifts-sdk to find
the best deals on gifts across Tonnel, Portals, and Fragment.

Usage:
    python examples/find_deals.py --gift "Plush Pepe" --max-price 500

Requirements:
    - Python 3.10+
    - pip install tg-gifts-sdk
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

# Add src to path for local development
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from tg_gifts_sdk import (
    TonnelAuth,
    PortalsAuth,
    FragmentAuth,
    UnifiedClient,
    SortOrder,
)


async def find_deals(
    gift_name: str,
    model: str | None = None,
    max_price: float | None = None,
    venues: list[str] | None = None,
) -> None:
    """
    Find and compare deals across marketplaces.

    Args:
        gift_name: Gift collection name to search
        model: Optional model/tier filter
        max_price: Maximum price filter
        venues: List of venues to search (default: all)
    """
    # Get auth from environment (optional)
    tonnel_auth = None
    portals_auth = None
    fragment_auth = None

    if os.environ.get("TONNEL_INIT_DATA"):
        tonnel_auth = TonnelAuth(init_data=os.environ["TONNEL_INIT_DATA"])
    if os.environ.get("PORTALS_INIT_DATA"):
        portals_auth = PortalsAuth(init_data=os.environ["PORTALS_INIT_DATA"])
    if os.environ.get("FRAGMENT_HASH"):
        fragment_auth = FragmentAuth(hash=os.environ["FRAGMENT_HASH"])

    print(f"Searching for {gift_name} across marketplaces...")
    if model:
        print(f"  Model: {model}")
    if max_price:
        print(f"  Max price: {max_price} TON")
    print()

    async with UnifiedClient(
        tonnel_auth=tonnel_auth,
        portals_auth=portals_auth,
        fragment_auth=fragment_auth,
        proxy=os.environ.get("PROXY"),
    ) as client:
        # Get floor prices
        print("=== Floor Prices ===")
        floors = await client.get_floor_stats(gift_name, model=model, venues=venues)
        for venue, stats in floors.items():
            if stats:
                min_price = min(s.floor_price for s in stats if s.floor_price)
                print(f"  {venue}: {min_price} TON")
            else:
                print(f"  {venue}: No data")
        print()

        # Get best deal
        print("=== Best Deal ===")
        best = await client.get_best_deal(gift_name, model=model)
        if best:
            print(f"  Venue: {best.venue.value}")
            print(f"  Price: {best.price_ton} TON")
            print(f"  Traits: {best.model or 'N/A'}, {best.backdrop or 'N/A'}, {best.symbol or 'N/A'}")
        else:
            print("  No listings found")
        print()

        # Stream and display listings
        print("=== All Listings ===")
        count = 0
        async for listing in client.stream_listings(
            gift_name=gift_name,
            model=model,
            min_price=None,
            max_price=max_price,
            venues=venues,
            sort=SortOrder.PRICE_ASC,
            max_pages_per_venue=2,
        ):
            print(
                f"  {listing.venue.value}: {listing.gift_name} @ "
                f"{listing.price_ton} TON (ID: {listing.gift_id})"
            )
            count += 1
            if count >= 20:
                print("  ... (truncated, showing first 20)")
                break

        if count == 0:
            print("  No listings found")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Find deals on Telegram gifts across marketplaces"
    )
    parser.add_argument(
        "--gift",
        "-g",
        default="Plush Pepe",
        help="Gift collection name",
    )
    parser.add_argument(
        "--model",
        "-m",
        help="Model/tier filter (e.g., 'Wizard')",
    )
    parser.add_argument(
        "--max-price",
        "-p",
        type=float,
        help="Maximum price in TON",
    )
    parser.add_argument(
        "--venues",
        "-v",
        nargs="+",
        choices=["tonnel", "portals", "fragment"],
        help="Venues to search",
    )

    args = parser.parse_args()

    asyncio.run(find_deals(
        gift_name=args.gift,
        model=args.model,
        max_price=args.max_price,
        venues=args.venues,
    ))


if __name__ == "__main__":
    main()
