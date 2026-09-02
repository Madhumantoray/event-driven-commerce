import pytest
from datetime import timedelta
import jwt

from shared.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
)

def test_password_hashing():
    password = "SuperSecretPassword123!"
    hashed = hash_password(password)
    
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False

def test_access_token():
    secret = "test-secret"
    data = {"sub": "user-123", "role": "admin"}
    token = create_access_token(data, secret)
    
    decoded = decode_token(token, secret)
    assert decoded["sub"] == "user-123"
    assert decoded["role"] == "admin"
    assert decoded["type"] == "access"
    assert "exp" in decoded

def test_refresh_token():
    secret = "test-secret"
    data = {"sub": "user-123", "role": "admin"}
    token = create_refresh_token(data, secret)
    
    decoded = decode_token(token, secret)
    assert decoded["sub"] == "user-123"
    assert decoded["role"] == "admin"
    assert decoded["type"] == "refresh"
    assert "exp" in decoded

def test_expired_token():
    secret = "test-secret"
    data = {"sub": "user-123"}
    # Create a token that expired 1 minute ago
    token = create_access_token(data, secret, expires_delta=timedelta(minutes=-1))
    
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(token, secret)

def test_invalid_token_signature():
    secret = "test-secret"
    data = {"sub": "user-123"}
    token = create_access_token(data, secret)
    
    with pytest.raises(jwt.InvalidSignatureError):
        decode_token(token, "wrong-secret")
