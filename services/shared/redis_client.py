from redis.asyncio import Redis

from fastapi import HTTPException, Request, status


async def create_redis(url: str) -> Redis:
    client = Redis.from_url(url, decode_responses=True)
    return client


async def cache_get(redis: Redis | None, key: str) -> str | None:
    if redis is None:
        return None
    return await redis.get(key)


async def cache_set(redis: Redis | None, key: str, value: str, ttl_seconds: int) -> None:
    if redis is None:
        return
    await redis.set(key, value, ex=ttl_seconds)


async def cache_delete(redis: Redis | None, *keys: str) -> None:
    if redis is None or not keys:
        return
    await redis.delete(*keys)


async def enforce_rate_limit(
    request: Request,
    redis: Redis | None,
    prefix: str,
    limit: int = 10,
    window_seconds: int = 60,
) -> None:
    if redis is None:
        return
    identity = request.client.host if request.client else "unknown"
    key = f"rate:{prefix}:{identity}:{window_seconds}"
    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, window_seconds)
    if count > limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
        )
