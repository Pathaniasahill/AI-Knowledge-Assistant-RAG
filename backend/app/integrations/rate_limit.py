import hashlib

from redis import Redis
from redis.exceptions import RedisError

from app.core.exceptions import AppError

_INCREMENT = """
local value = redis.call('INCR', KEYS[1])
if value == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return value
"""


class AuthRateLimiter:
    def __init__(self, redis_url: str):
        self.client = Redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2)

    def check(self, remote: str, identity: str = "") -> None:
        keys = (
            [(f"remote:{remote}", 30), (f"identity:{identity}", 10)]
            if identity
            else [(f"remote:{remote}", 30)]
        )
        try:
            for value, maximum in keys:
                digest = hashlib.sha256(value.encode()).hexdigest()
                count = self.client.eval(_INCREMENT, 1, f"knowbase:auth:{digest}", 60)
                if count > maximum:
                    raise AppError(
                        "RATE_LIMITED", "Too many authentication attempts. Try later", 429
                    )
        except RedisError as exc:
            raise AppError(
                "AUTH_UNAVAILABLE", "Authentication is temporarily unavailable", 503
            ) from exc
