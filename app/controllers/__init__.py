"""Controller package exports."""

from app.controllers.api_controller import router as api_router
from app.controllers.web_controller import router as web_router

__all__ = ["api_router", "web_router"]
