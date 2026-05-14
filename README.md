# tg-gifts-sdk

![Python](https://img.shields.io/badge/python-3.10+-blue.svg)
![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)
[![PyPI version](https://badge.fury.io/py/tg-gifts-sdk.svg)](https://badge.fury.io/py/tg-gifts-sdk)
[![codecov](https://codecov.io/gh/tg-gifts-sdk/tg-gifts-sdk/branch/main/graph/badge.svg)](https://codecov.io/gh/tg-gifts-sdk/tg-gifts-sdk)

Unified async Python SDK for Telegram Gifts Marketplaces.

Access Tonnel, Portals, and Fragment gift marketplaces with a single, consistent interface.

## Features

- **Async-native**: Built with `asyncio` + `httpx` for high-performance concurrent operations
- **Unified API**: Consistent data models across all marketplaces
- **Retry & Backoff**: Built-in retry logic with configurable exponential backoff
- **Rate Limiting**: Per-venue rate limiting to avoid being blocked
- **Proxy Support**: First-class proxy configuration for residential IP rotation
- **Type Hints**: Full type annotations, mypy strict mode compatible
- **Pluggable Auth**: Credential rotation support via auth abstractions

## Installation

```bash
pip install tg-gifts-sdk
```

For development:

```bash
pip install tg-gifts-sdk[dev]
```

## Quick Start

```python
import asyncio
from tg_gifts_sdk import UnifiedClient, TonnelAuth, PortalsAuth

async def main():
    # Initialize with auth (optional but required for some operations)
    async with UnifiedClient(
        tonnel_auth=TonnelAuth(init_data="your_tonnel_init_data"),
        portals_auth=PortalsAuth(init_data="your_portals_init_data"),
        proxy="http://user:pass@host:8080",  # Optional proxy
    ) as client:
        
        # Get floor prices across all venues
        floors = await client.get_floor_stats("Plush Pepe")
        for venue, stats in floors.items():
            print(f"{venue}: {stats}")
        
        # Stream listings with automatic pagination
        async for listing in client.stream_listings(
            gift_name="Plush Pepe",
            min_price=100,
        ):
            print(f"{listing.venue}: {listing.gift_name} @ {listing.price_ton} TON")
        
        # Find the best deal across venues
        best_deal = await client.get_best_deal("Plush Pepe", model="Wizard (1.5%)")
        if best_deal:
            print(f"Best deal: {best_deal.venue} @ {best_deal.price_ton} TON")

asyncio.run(main())
```

## Using Individual Clients

### Tonnel

```python
from tg_gifts_sdk import TonnelClient, TonnelAuth

async with TonnelClient(auth=TonnelAuth(init_data="...")) as client:
    # Get listings
    listings = await client.get_listings(gift_name="Plush Pepe")
    
    # Get floor stats (requires auth)
    floors = await client.get_floor_stats("Plush Pepe")
    
    # Buy a gift (requires auth)
    result = await client.buy_gift(gift_id=123456, price=100.5)
```

### Portals

```python
from tg_gifts_sdk import PortalsClient, PortalsAuth

async with PortalsClient(auth=PortalsAuth(init_data="...")) as client:
    # Get listings
    listings = await client.get_listings(gift_name="Plush Pepe")
    
    # Get your balance (requires auth)
    balance = await client.get_balance()
```

### Fragment

```python
from tg_gifts_sdk import FragmentClient, FragmentAuth

async with FragmentClient(auth=FragmentAuth(hash="your_fragment_hash")) as client:
    # Get listings
    listings = await client.get_listings(gift_name="Plush Pepe")
    
    # Get collections
    collections = await client.get_collections()
```

## Data Models

### Listing

```python
from tg_gifts_sdk import Listing

listing = Listing(
    gift_id="123",
    gift_name="Plush Pepe",
    model="Wizard",
    backdrop="Onyx Black",
    symbol="Illuminati",
    price_ton=100.5,
    venue=Venue.TONNEL,
)
```

### FloorStats

```python
from tg_gifts_sdk import FloorStats

stats = FloorStats(
    gift_name="Plush Pepe",
    model="Wizard (1.5%)",
    floor_price=50.0,
    count=100,
    rarity=1.5,
)
```

## Configuration

```python
from tg_gifts_sdk import ClientConfig, RetryConfig, RateLimitConfig

config = ClientConfig(
    timeout=30.0,
    retry=RetryConfig(
        max_attempts=5,
        wait_min=1.0,
        wait_max=30.0,
    ),
    proxy="http://proxy:8080",
)

# Rate limiting per venue
config.rate_limits["tonnel"] = RateLimitConfig(requests_per_second=2.0)
config.rate_limits["fragment"] = RateLimitConfig(requests_per_second=1.0)
```

## Authentication

### Getting init_data

1. Open [market.tonnel.network](https://market.tonnel.network)
2. Login to your account
3. Open DevTools (F12) → Application → Local Storage
4. Copy the value of `web-initData`

## API Reference

See the [full documentation](https://tg-gifts-sdk.readthedocs.io) for detailed API reference.

## License

Apache License 2.0 - see [LICENSE](LICENSE) for details.

---

## Русская версия README

### Описание

`tg-gifts-sdk` — унифицированный асинхронный Python SDK для маркетплейсов подарков Telegram. Обеспечивает доступ к Tonnel, Portals и Fragment через единый интерфейс.

### Установка

```bash
pip install tg-gifts-sdk
```

### Пример использования

```python
import asyncio
from tg_gifts_sdk import UnifiedClient, TonnelAuth

async def main():
    async with UnifiedClient(
        tonnel_auth=TonnelAuth(init_data="your_init_data"),
    ) as client:
        # Получить объявления
        async for listing in client.stream_listings(gift_name="Plush Pepe"):
            print(f"{listing.venue}: {listing.price_ton} TON")

asyncio.run(main())
```

### Поддерживаемые маркетплейсы

- **Tonnel** — `TonnelClient` (tonnel.network)
- **Portals** — `PortalsClient` (portals-market.com)
- **Fragment** — `FragmentClient` (fragment.com)

### Конфигурация

SDK поддерживает:
- Retry с экспоненциальной задержкой
- Rate limiting для каждого маркетплейса
- Прокси для обхода блокировок
- Полные аннотации типов (mypy strict compatible)

### Лицензия

Apache 2.0
