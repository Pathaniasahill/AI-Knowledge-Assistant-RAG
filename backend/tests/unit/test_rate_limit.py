from unittest.mock import Mock

import pytest
from redis.exceptions import ConnectionError

from app.core.exceptions import AppError
from app.integrations.rate_limit import AuthRateLimiter


def test_limiter_fails_closed_when_redis_is_unavailable():
    limiter = AuthRateLimiter("redis://127.0.0.1:1/0")
    limiter.client = Mock()
    limiter.client.eval.side_effect = ConnectionError("private infrastructure details")
    with pytest.raises(AppError) as error:
        limiter.check("127.0.0.1", "PRIVATE@EXAMPLE.COM")
    assert error.value.status_code == 503
    assert "private infrastructure" not in str(error.value)


def test_limiter_uses_hashed_identity_keys_and_an_atomic_expiring_window():
    limiter = AuthRateLimiter("redis://127.0.0.1:1/0")
    limiter.client = Mock()
    limiter.client.eval.return_value = 11
    with pytest.raises(AppError) as error:
        limiter.check("127.0.0.1", "PRIVATE@EXAMPLE.COM")
    assert error.value.status_code == 429
    for call in limiter.client.eval.call_args_list:
        assert "PRIVATE@EXAMPLE.COM" not in call.args[2]
        assert call.args[3] == 60
