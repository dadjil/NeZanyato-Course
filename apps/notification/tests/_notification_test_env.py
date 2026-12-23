import os

TEST_JWT_SECRET = "test-only-jwt-secret-with-at-least-32-characters"
TEST_JWT_ISSUER = "nezanyato-auth"
TEST_CSRF_TOKEN = "test-only-csrf-token"

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault(
    "NOTIFICATION_DATABASE_URL",
    "postgresql+asyncpg://notification:notification@localhost:5432/notification",
)
os.environ.setdefault("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
os.environ.setdefault("JWT_SECRET", TEST_JWT_SECRET)
os.environ.setdefault("JWT_ISSUER", TEST_JWT_ISSUER)
