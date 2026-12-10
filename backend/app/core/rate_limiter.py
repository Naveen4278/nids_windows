import time
from collections import defaultdict
from typing import Dict, List, Tuple
from fastapi import Request, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response
from backend.app.config import settings
from backend.app.logging_config import logger

class InMemoryRateLimiter:

    def __init__(self):
        self._requests: Dict[str, List[float]] = defaultdict(list)

    def is_allowed(self, key: str, max_requests: int, window_seconds: int=60) -> Tuple[bool, int, int]:
        now = time.time()
        cutoff = now - window_seconds
        timestamps = [t for t in self._requests[key] if t > cutoff]
        self._requests[key] = timestamps
        if len(timestamps) < max_requests:
            self._requests[key].append(now)
            remaining = max_requests - len(self._requests[key])
            return (True, remaining, 0)
        else:
            oldest = timestamps[0]
            retry_after = max(1, int(oldest + window_seconds - now))
            return (False, 0, retry_after)

    def reset(self) -> None:
        self._requests.clear()
rate_limiter = InMemoryRateLimiter()

class SecurityHeadersAndRateLimitMiddleware(BaseHTTPMiddleware):
    EXEMPT_PATHS = {'/', '/health', '/api/health', '/docs', '/redoc', '/openapi.json'}

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        if path not in self.EXEMPT_PATHS:
            forwarded = request.headers.get('x-forwarded-for')
            client_ip = forwarded.split(',')[0].strip() if forwarded else request.client.host if request.client else 'unknown'
            if path == '/api/v1/auth/login':
                max_req = settings.LOGIN_RATE_LIMIT_PER_MINUTE
                rate_key = f'auth:{client_ip}'
            else:
                max_req = settings.RATE_LIMIT_PER_MINUTE
                rate_key = f'general:{client_ip}'
            allowed, remaining, retry_after = rate_limiter.is_allowed(rate_key, max_req)
            if not allowed:
                logger.warning(f'Rate limit exceeded for client {client_ip} on {path}. Retry after {retry_after}s.')
                response = JSONResponse(status_code=status.HTTP_429_TOO_MANY_REQUESTS, content={'detail': f'Rate limit exceeded. Maximum {max_req} requests per minute permitted.', 'retry_after_seconds': retry_after})
                response.headers['Retry-After'] = str(retry_after)
                response.headers['X-RateLimit-Limit'] = str(max_req)
                response.headers['X-RateLimit-Remaining'] = '0'
                self._apply_security_headers(response)
                return response
        response = await call_next(request)
        self._apply_security_headers(response)
        return response

    @staticmethod
    def _apply_security_headers(response: Response) -> None:
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response.headers['Permissions-Policy'] = 'geolocation=(), camera=(), microphone=()'
