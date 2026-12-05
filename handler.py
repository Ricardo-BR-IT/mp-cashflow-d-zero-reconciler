import json
import hmac
import hashlib
import re
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict

# MP-Cashflow-D-Zero-Reconciler Constants
PIX_FEE_RATE = Decimal("0.0099")
CHECKOUT_TRANSPARENTE_BASE = Decimal("0.0399")
LIBERATION_SCHEDULES = {"D0": 0, "D14": 14, "D30": 30}

def _calculate_net(gross: Decimal, fee_pct: Decimal, is_pix: bool) -> Decimal:
    """Calculates expected net amount based on MP fee structures."""
    rate = PIX_FEE_RATE if is_pix else fee_pct
    return (gross * (Decimal("1") - rate)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def _validate_cnpj(cnpj: str) -> bool:
    """Validates CNPJ using Mod-11 algorithm."""
    clean = re.sub(r"\D", "", cnpj)
    if len(clean) != 14: return False
    def get_digit(data: str, weights: list) -> int:
        s = sum(int(d) * w for d, w in zip(data, weights))
        return 0 if s % 11 < 2 else 11 - (s % 11)
    w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    w2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    return get_digit(clean[:12], w1) == int(clean[12]) and get_digit(clean[:13], w2) == int(clean[13])

def execute_action(action: str, payload: dict, tenant_ctx: dict) -> dict:
    """Core domain logic for MP-Cashflow-D-Zero-Reconciler."""
    try:
        gross = Decimal(str(payload.get("gross_amount", 0)))
        net_received = Decimal(str(payload.get("net_received_amount", 0)))
        is_pix = payload.get("is_pix_transaction", False)
        fee_pct = Decimal(str(payload.get("fee_percentage_applied", 0))) / 100
    except Exception as e:
        raise ValueError(f"Invalid numeric payload: {e}")

    if action == "reconcile_payout_variance":
        expected = _calculate_net(gross, fee_pct, is_pix)
        variance = net_received - expected
        return {
            "status": "MATCH" if variance == 0 else "DISCREPANCY",
            "expected_net": float(expected),
            "variance": float(variance),
            "reconciliation_timestamp": datetime.utcnow().isoformat()
        }

    elif action == "forecast_liquidity_by_liberation_date":
        days = LIBERATION_SCHEDULES.get(payload.get("schedule", "D14"), 14)
        release_date = (datetime.utcnow() + timedelta(days=days)).isoformat()
        return {"forecasted_release": release_date, "amount": float(gross), "liquidity_tier": "D+" + str(days)}

    elif action == "audit_fee_structure_compliance":
        is_compliant = fee_pct >= (PIX_FEE_RATE if is_pix else CHECKOUT_TRANSPARENTE_BASE)
        return {"compliant": is_compliant, "merchant_id": payload.get("merchant_account_id")}

    return {"error": "Unknown action", "action": action}

def handle_webhook(event_type: str, payload: dict, tenant_ctx: dict) -> dict:
    """Classifies and processes Mercado Pago webhooks."""
    # HMAC verification simulation
    signature = tenant_ctx.get("x_signature", "")
    secret = tenant_ctx.get("webhook_secret", "").encode()
    if secret and signature:
        expected = hmac.new(secret, json.dumps(payload).encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            return {"handled": False, "reason": "Invalid signature"}

    result = {}
    if event_type in ["payment.created", "payment.updated"]:
        result = execute_action("reconcile_payout_variance", payload, tenant_ctx)
    elif event_type == "invoice.payment_failed":
        result = {"action": "trigger_pix_fallback", "status": "pending_retry"}
    
    return {
        "handled": True,
        "event_type": event_type,
        "processed_at": datetime.utcnow().isoformat(),
        "data": result
    }

def get_api_client(tenant_ctx: dict):
    """Helper for authenticated Mercado Pago API calls."""
    token = tenant_ctx.get("access_token")
    if not token: return None
    # Optional: return httpx.Client(headers={"Authorization": f"Bearer {token}"})
    return {"client": "ready", "auth": "bearer"}