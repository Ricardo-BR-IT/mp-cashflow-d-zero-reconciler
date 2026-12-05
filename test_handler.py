import pytest
import hmac
import hashlib
import json
from decimal import Decimal
from datetime import datetime
from handler import execute_action, handle_webhook

@pytest.fixture
def base_ctx():
    return {"webhook_secret": "super-secret-key", "x_signature": None}

def test_reconcile_payout_variance_logic():
    """Test primary reconciliation logic with standard PIX payload."""
    payload = {
        "gross_amount": 100.0,
        "net_received_amount": 99.01,
        "fee_percentage_applied": 1.5,
        "is_pix_transaction": True
    }
    result = execute_action("reconcile_payout_variance", payload, {})
    
    # Expected: 100 * (1 - 0.0099) = 99.01
    assert result["status"] == "MATCH"
    assert result["expected_net"] == 99.01
    assert result["variance"] == 0.0
    assert "reconciliation_timestamp" in result

def test_liquidity_forecast_and_compliance():
    """Test secondary actions with edge-case values."""
    # Test Liquidity Forecast
    payload_liq = {"gross_amount": 5000.0, "schedule": "D30"}
    res_liq = execute_action("forecast_liquidity_by_liberation_date", payload_liq, {})
    assert res_liq["liquidity_tier"] == "D+30"
    assert res_liq["amount"] == 5000.0
    
    # Test Compliance (Checkout Transparente: 3.99% base)
    payload_comp = {
        "gross_amount": 1000.0,
        "fee_percentage_applied": 3.5,
        "is_pix_transaction": False,
        "merchant_account_id": "ACC-123"
    }
    res_comp = execute_action("audit_fee_structure_compliance", payload_comp, {})
    assert res_comp["compliant"] is False  # 3.5 < 3.99

def test_handle_webhook_with_signature():
    """Test webhook handling with valid HMAC signature."""
    payload = {"gross_amount": 100.0, "net_received_amount": 99.01, "is_pix_transaction": True}
    secret = "secret123"
    signature = hmac.new(secret.encode(), json.dumps(payload).encode(), hashlib.sha256).hexdigest()
    
    ctx = {"webhook_secret": secret, "x_signature": signature}
    result = handle_webhook("payment.created", payload, ctx)
    
    assert result["handled"] is True
    assert result["event_type"] == "payment.created"
    assert result["data"]["status"] == "MATCH"

def test_invalid_payload_resilience():
    """Test system resilience against malformed inputs."""
    # Test non-numeric values
    with pytest.raises(ValueError, match="Invalid numeric payload"):
        execute_action("reconcile_payout_variance", {"gross_amount": "abc"}, {})
    
    # Test unknown action
    res = execute_action("unknown_action", {"gross_amount": 10}, {})
    assert "error" in res
    assert res["action"] == "unknown_action"

def test_webhook_invalid_signature():
    """Test security rejection on invalid HMAC."""
    ctx = {"webhook_secret": "real", "x_signature": "fake"}
    result = handle_webhook("payment.created", {}, ctx)
    assert result["handled"] is False
    assert result["reason"] == "Invalid signature"

def test_zero_value_boundary():
    """Test boundary conditions with zero amounts."""
    payload = {
        "gross_amount": 0,
        "net_received_amount": 0,
        "is_pix_transaction": True
    }
    result = execute_action("reconcile_payout_variance", payload, {})
    assert result["expected_net"] == 0.0
    assert result["variance"] == 0.0
    assert result["status"] == "MATCH"