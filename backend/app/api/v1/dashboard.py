from fastapi import APIRouter, Depends, HTTPException
from typing import Dict, Any
from decimal import Decimal, ROUND_HALF_UP
from app.services.cache import get_revenue_summary
from app.core.auth import authenticate_request as get_current_user

router = APIRouter()

@router.get("/dashboard/summary")
async def get_dashboard_summary(
    property_id: str,
    current_user: dict = Depends(get_current_user)
) -> Dict[str, Any]:
    
    tenant_id = getattr(current_user, "tenant_id", "default_tenant") or "default_tenant"
    
    revenue_data = await get_revenue_summary(property_id, tenant_id)
    
    # FIX: The original code did `float(revenue_data['total'])` which introduces
    # IEEE 754 floating-point precision errors. The database stores total_amount as
    # NUMERIC(10,3) — exact decimal arithmetic. Values like 333.333 cannot be
    # represented precisely as a binary float, so sums would drift by fractions of
    # a cent. Using Decimal.quantize() preserves exact arithmetic and rounds to
    # 2 decimal places using banker's rounding. Returning as a string avoids any
    # further precision loss during JSON serialization.
    total_revenue = Decimal(str(revenue_data['total'])).quantize(
        Decimal('0.01'), rounding=ROUND_HALF_UP
    )
    
    return {
        "property_id": revenue_data['property_id'],
        "total_revenue": str(total_revenue),
        "currency": revenue_data['currency'],
        "reservations_count": revenue_data['count']
    }
