# Testing Infrastructure

This directory contains pytest-based tests with async support for the Guild Hall backend.

## Setup

### Database Configuration

This project uses **remote Supabase** for the database. To run tests:

1. Set the `TEST_DATABASE_URL` environment variable:
   ```bash
   export TEST_DATABASE_URL="postgresql+asyncpg://USER:PASS@HOST:PORT/DATABASE"
   ```

2. Or use a `.env` file in the backend directory:
   ```
   TEST_DATABASE_URL=postgresql+asyncpg://USER:PASS@HOST:PORT/DATABASE
   ```

3. The test database should be separate from your development database to avoid data conflicts.

### Running Tests

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run specific test file
pytest tests/unit/test_sample.py

# Run with coverage
pytest --cov=app --cov-report=html

# Run only unit tests (fast, no external dependencies)
pytest -m unit

# Run only integration tests
pytest -m integration
```

## Test Structure

- `tests/unit/` - Unit tests that test individual components in isolation
- `tests/integration/` - Integration tests that test multiple components together
- `tests/conftest.py` - Shared pytest fixtures and configuration

## Available Fixtures

### `async_engine` (session scope)
Creates async SQLAlchemy engine for test database. Automatically creates all tables before session and drops them after.

### `db_session` (function scope)
Provides AsyncSession with automatic rollback after each test. This ensures test isolation - changes in one test don't affect others.

**Usage:**
```python
async def test_something(db_session: AsyncSession) -> None:
    user = User(email="test@example.com", ...)
    db_session.add(user)
    await db_session.commit()
    # Automatically rolled back after test completes
```

### `async_client` (function scope)
Provides httpx.AsyncClient for testing FastAPI endpoints without starting a server.

**Usage:**
```python
async def test_endpoint(async_client: AsyncClient) -> None:
    response = await async_client.get("/health")
    assert response.status_code == 200
```

### `test_user` (function scope)
Factory fixture that creates a test user with hashed password.

**Usage:**
```python
async def test_with_user(test_user: User) -> None:
    assert test_user.email == "test@example.com"
    assert test_user.points == 100
```

### `test_quest` (function scope)
Factory fixture that creates a test quest with 2 objectives.

**Usage:**
```python
async def test_with_quest(test_quest: Quest, db_session: AsyncSession) -> None:
    assert test_quest.title == "Test Quest"
    assert len(test_quest.objectives) == 2
```

## Writing Tests

### Test Markers

Tests should be marked with appropriate markers:

```python
@pytest.mark.unit  # Unit test (no external dependencies)
async def test_something() -> None:
    ...

@pytest.mark.integration  # Integration test (requires database)
async def test_something_else() -> None:
    ...
```

### Async Tests

All tests that use async fixtures must be defined as `async def`:

```python
async def test_async_example(db_session: AsyncSession) -> None:
    result = await db_session.execute(select(User))
    users = result.scalars().all()
    assert len(users) >= 0
```

### Test Isolation

The `db_session` fixture automatically rolls back all changes after each test. This means:

1. ✅ Each test starts with a clean database state
2. ✅ Tests can run in any order without conflicts
3. ✅ No manual cleanup needed

Example:
```python
async def test_1(db_session: AsyncSession) -> None:
    user = User(email="test@example.com", ...)
    db_session.add(user)
    await db_session.commit()
    # User exists in this test

async def test_2(db_session: AsyncSession) -> None:
    result = await db_session.execute(select(User))
    # User from test_1 does NOT exist here (rolled back)
    assert result.scalar_one_or_none() is None
```

## Configuration

Test configuration is in `pyproject.toml`:

```toml
[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "session"
addopts = "-v --tb=short --strict-markers"
markers = [
    "unit: Unit tests that don't require external services",
    "integration: Integration tests that require database",
    "smoke: Smoke tests for CI pipeline validation",
    "slow: Tests that are slow to run",
]
```

## Troubleshooting

### Database Connection Errors

If you see `asyncpg.exceptions.InvalidPasswordError` or similar:

1. Check that `TEST_DATABASE_URL` is set correctly
2. Verify the database exists
3. Confirm credentials are correct
4. Ensure the database is accessible (not behind firewall)

### Fixture Not Found

If you see `fixture 'db_session' not found`:

1. Check that `tests/conftest.py` exists
2. Verify pytest is discovering the conftest file (run `pytest --fixtures`)

### Import Errors

If you see import errors:

1. Check that `pythonpath = ["src"]` is in pyproject.toml
2. Verify you're running pytest from the backend directory
3. Ensure all packages have `__init__.py` files
