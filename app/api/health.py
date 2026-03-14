"""Health check endpoint for ALB and readiness probes."""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Return status and version for ALB health checks."""
    return {"status": "ok", "version": "1.0.0"}
