import unittest
from datetime import timedelta

from fastapi import HTTPException
from pydantic import ValidationError

from app.models.auth import AccountRole
from app.routers.worms import _validate_requested_date
from app.schemas.auth import UsernameRegisterIn
from app.security import hash_password, verify_password
from app.utils.time import today_ist


class PasswordCredentialTests(unittest.TestCase):
    def test_password_hash_verifies_without_storing_plaintext(self) -> None:
        encoded = hash_password("a-long-password")
        self.assertNotIn("a-long-password", encoded)
        self.assertTrue(verify_password("a-long-password", encoded))
        self.assertFalse(verify_password("incorrect-password", encoded))

    def test_signup_accepts_six_character_password_and_rejects_shorter(self) -> None:
        profile = {"name": "Test Buyer", "phone": "+919876543210"}
        account = UsernameRegisterIn(
            role=AccountRole.BUYER,
            username="samplebuyer",
            password="123456",
            buyer_profile=profile,
        )
        self.assertEqual(account.password, "123456")
        with self.assertRaises(ValidationError):
            UsernameRegisterIn(
                role=AccountRole.BUYER,
                username="samplebuyer",
                password="12345",
                buyer_profile=profile,
            )


class WormOrderDateTests(unittest.TestCase):
    def test_order_dates_are_limited_to_today_through_14_days(self) -> None:
        today = today_ist()
        _validate_requested_date(today.isoformat())
        _validate_requested_date((today + timedelta(days=14)).isoformat())
        with self.assertRaises(HTTPException):
            _validate_requested_date((today - timedelta(days=1)).isoformat())
        with self.assertRaises(HTTPException):
            _validate_requested_date((today + timedelta(days=15)).isoformat())
