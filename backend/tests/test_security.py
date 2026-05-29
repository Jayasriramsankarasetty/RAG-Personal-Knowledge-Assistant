"""
Security utility tests — JWT tokens, password hashing.
"""
import pytest
import time
from jose import JWTError
from datetime import timedelta

from app.core.security import (
    hash_password, verify_password,
    create_access_token, create_refresh_token,
    decode_token, verify_access_token,
)


class TestPasswordHashing:
    def test_hash_and_verify(self):
        pwd = "supersecret123"
        hashed = hash_password(pwd)
        assert hashed != pwd
        assert verify_password(pwd, hashed)

    def test_wrong_password_fails(self):
        hashed = hash_password("correct")
        assert not verify_password("wrong", hashed)

    def test_different_hashes(self):
        """Same password should produce different hashes (bcrypt salt)."""
        h1 = hash_password("same")
        h2 = hash_password("same")
        assert h1 != h2
        # But both should verify correctly
        assert verify_password("same", h1)
        assert verify_password("same", h2)


class TestJWTTokens:
    def test_access_token_decode(self):
        token = create_access_token(subject=42)
        user_id = verify_access_token(token)
        assert user_id == "42"

    def test_refresh_token_type(self):
        token = create_refresh_token(subject=99)
        payload = decode_token(token)
        assert payload["type"] == "refresh"
        assert payload["sub"] == "99"

    def test_access_token_type(self):
        token = create_access_token(subject=1)
        payload = decode_token(token)
        assert payload["type"] == "access"

    def test_refresh_token_rejected_as_access(self):
        """A refresh token should not pass verify_access_token."""
        token = create_refresh_token(subject=1)
        with pytest.raises(JWTError):
            verify_access_token(token)

    def test_expired_token(self):
        token = create_access_token(subject=1, expires_delta=timedelta(seconds=-1))
        with pytest.raises(JWTError):
            decode_token(token)

    def test_tampered_token(self):
        token = create_access_token(subject=1)
        tampered = token[:-5] + "xxxxx"
        with pytest.raises(JWTError):
            decode_token(tampered)

    def test_token_subject_string(self):
        """Subject is always returned as a string."""
        token = create_access_token(subject=123)
        uid = verify_access_token(token)
        assert isinstance(uid, str)
        assert uid == "123"
