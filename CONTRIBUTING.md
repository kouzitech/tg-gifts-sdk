# Contributing to tg-gifts-sdk

Thank you for your interest in contributing to tg-gifts-sdk!

## Development Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/tg-gifts-sdk/tg-gifts-sdk.git
   cd tg-gifts-sdk
   ```

2. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install the package with dev dependencies:
   ```bash
   pip install -e ".[dev]"
   ```

4. Run the tests:
   ```bash
   pytest
   ```

5. Run linting:
   ```bash
   ruff check src/
   ruff check tests/
   ```

6. Run type checking:
   ```bash
   mypy src/
   ```

## Code Style

- Follow PEP 8
- Use type hints for all functions
- Write docstrings for public APIs
- Keep lines under 100 characters
- Use `ruff` for formatting and linting

## Testing

- Write tests for all new functionality
- Ensure tests pass before submitting PR
- Aim for >85% code coverage

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src/tg_gifts_sdk --cov-report=html

# Run specific test file
pytest tests/test_models.py

# Run tests matching a pattern
pytest -k "test_listing"
```

## Submitting Changes

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Bug Reports

Please report bugs via GitHub Issues with:
- Python version
- Package version
- Minimal reproduction case
- Expected vs actual behavior

## Questions?

Feel free to open an issue for questions or discussions.
