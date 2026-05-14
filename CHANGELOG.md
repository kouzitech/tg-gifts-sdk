# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2024-05-15

### Added
- Initial release
- `TonnelClient` - Async client for Tonnel marketplace
- `PortalsClient` - Async client for Portals marketplace
- `FragmentClient` - Async client for Fragment.com
- `UnifiedClient` - Unified interface for all marketplaces
- Data models: `Listing`, `Gift`, `FloorStats`, `Trait`
- Auth classes: `TonnelAuth`, `PortalsAuth`, `FragmentAuth`
- Configuration: `ClientConfig`, `RetryConfig`, `RateLimitConfig`, `ProxyConfig`
- Rate limiting with `asyncio.Semaphore`
- Retry with exponential backoff via tenacity
- Proxy support
- Full type hints (mypy strict compatible)
- Unit tests for all modules
- Example scripts

### Features
- Get listings with filtering by gift name, model, backdrop, symbol
- Stream listings with automatic pagination
- Get floor price statistics
- Get gift details
- Get user balance (requires auth)
- Buy gifts (requires auth)
- List gifts for sale (requires auth)
- Cancel sales (requires auth)

## [Unreleased]

### Planned
- Documentation site with mkdocs-material
- Integration tests with real API
- Property-based tests with Hypothesis
- Auto-publish to PyPI on git tag
