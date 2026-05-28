from __future__ import annotations

import os
import time
from collections import defaultdict

from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_requests: int = 60, window_seconds: int = 60):
        super().__init__(app)
        env = os.environ.get("ENV", "development").lower()
        auth_disabled = os.environ.get("API_AUTH_DISABLED", "false").lower() in {"1", "true", "yes", "on"}
        if env != "production" or auth_disabled:
            max_requests = 300
        self.max_requests = max_requests
        self.window = window_seconds
        self._requests: dict = {}

    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/health", "/metrics"):
            return await call_next(request)

        auth = request.headers.get("Authorization", "")
        client_host = request.client.host if request.client else "unknown"
        client_key = auth.replace("Bearer ", "").strip() or client_host
        now = time.time()

        timestamps = self._requests.get(client_key, [])
        timestamps = [t for t in timestamps if now - t < self.window]

        if len(timestamps) >= self.max_requests:
            raise HTTPException(
                status_code=429,
                detail=f"Limite de {self.max_requests} requisicoes por {self.window}s excedido para esta chave",
            )

        timestamps.append(now)
        self._requests[client_key] = timestamps

        if len(self._requests) > 10000:
            cutoff = now - self.window
            self._requests = {k: [t for t in v if t > cutoff] for k, v in self._requests.items() if any(t > cutoff for t in v)}

        return await call_next(request)
