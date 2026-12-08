import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from app.core.exceptions import AppError
from app.integrations.rate_limit import AuthRateLimiter


def test_redis_limits_concurrent_attempts_and_sets_a_bounded_expiry():
    url = os.getenv("TEST_REDIS_URL")
    if not url:
        pytest.skip("Set TEST_REDIS_URL to opt into a disposable Redis limiter test key")
    limiter = AuthRateLimiter(url)
    remote = f"test-only-{uuid4().hex}"
    key = "knowbase:auth:" + hashlib.sha256(f"remote:{remote}".encode()).hexdigest()

    def attempt(_):
        try:
            limiter.check(remote)
            return True
        except AppError as exc:
            assert exc.status_code == 429
            return False

    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(attempt, range(32)))
        assert sum(outcomes) == 30
        assert 0 < limiter.client.ttl(key) <= 60
    finally:
        limiter.client.delete(key)
        limiter.client.close()
