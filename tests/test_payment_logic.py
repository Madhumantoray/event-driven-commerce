import pytest
import sys
import os

# We need to import from payment service which is not normally in PYTHONPATH in the same way
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../services/payment-service')))
from app.consumers import _outcome

def test_payment_outcome_determination():
    # Success cases
    assert _outcome("tok_ok") == "succeeded"
    assert _outcome("tok_12345") == "succeeded"
    assert _outcome("") == "succeeded"  # Defaults to tok_ok
    assert _outcome(None) == "succeeded"
    
    # Failure cases
    assert _outcome("tok_fail") == "failed"
    assert _outcome("fail_card") == "failed"
    assert _outcome("TOK_FAIL_123") == "failed"
    
    # Timeout cases
    assert _outcome("tok_timeout") == "timeout"
    assert _outcome("timeout_card") == "timeout"
    assert _outcome("TOK_TIMEOUT_123") == "timeout"
