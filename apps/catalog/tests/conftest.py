import os

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault(
    "CATALOG_DATABASE_URL",
    "postgresql+asyncpg://catalog:catalog@localhost:5432/catalog",
)
