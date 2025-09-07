import asyncio
import random
import uvicorn
from fastapi import FastAPI, Request
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from starlette.responses import RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.api import api_router
from app.settings import settings


class RandomDelayMiddleware(BaseHTTPMiddleware):
    """Middleware to add random delay between 2-5 seconds for rate limiting"""
    
    def __init__(self, app, min_delay: float = 2.0, max_delay: float = 5.0):
        super().__init__(app)
        self.min_delay = min_delay
        self.max_delay = max_delay
    
    async def dispatch(self, request: Request, call_next):
        # Add random delay before processing the request
        if settings.RATE_LIMITING_ENABLE:
            delay = random.uniform(self.min_delay, self.max_delay)
            await asyncio.sleep(delay)
        
        response = await call_next(request)
        return response


limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[settings.RATE_LIMITING_FREQUENCY],
    enabled=settings.RATE_LIMITING_ENABLE,
)
app = FastAPI(title="Transfermarkt API")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(RandomDelayMiddleware, min_delay=settings.RATE_LIMITING_MIN_DELAY, max_delay=settings.RATE_LIMITING_MAX_DELAY)
app.include_router(api_router)


@app.get("/", include_in_schema=False)
def docs_redirect():
    return RedirectResponse(url="/docs")


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
