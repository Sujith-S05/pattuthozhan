import unittest

from fastapi import HTTPException
from pydantic import ValidationError

from app.models.auth import AccountRole
from app.routers.shared_passbooks import PASSBOOK_VIEW_ROLES
from app.routers.worms import _validate_requested_date
from app.schemas.auth import AdminOfficerCreateIn, UsernameRegisterIn
from app.schemas.shared_passbooks import SharedPassbookPlotOut, SharedPassbookProfileOut
from app.security import hash_password, verify_password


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
    def test_order_dates_allow_only_listed_days_without_a_future_limit(self) -> None:
        for day in (5, 10, 15, 20, 25):
            _validate_requested_date(f"2099-01-{day:02d}")
        with self.assertRaises(HTTPException):
            _validate_requested_date("2099-01-06")
        with self.assertRaises(HTTPException):
            _validate_requested_date("2000-01-05")


class SharedPassbookPrivacyTests(unittest.TestCase):
    def test_shared_passbooks_do_not_include_direct_contact_or_survey_numbers(self) -> None:
        self.assertNotIn("phone", SharedPassbookProfileOut.model_fields)
        self.assertNotIn("seed_act_reg_no", SharedPassbookProfileOut.model_fields)
        self.assertNotIn("survey_no", SharedPassbookPlotOut.model_fields)

    def test_shared_passbooks_are_available_to_every_account_role(self) -> None:
        self.assertIn(AccountRole.SERICULTURE_OFFICER, PASSBOOK_VIEW_ROLES)


class OfficerProvisioningTests(unittest.TestCase):
    def test_officer_accounts_normalize_input_and_cannot_self_register(self) -> None:
        officer = AdminOfficerCreateIn(
            name="District Officer",
            username="Officer_One",
            password="secure1",
            taluk_cluster="tc_dharmapuri",
        )
        self.assertEqual(officer.username, "officer_one")
        self.assertEqual(officer.taluk_cluster, "TC_DHARMAPURI")
        with self.assertRaises(ValidationError):
            UsernameRegisterIn(
                role=AccountRole.SERICULTURE_OFFICER,
                username="officer_two",
                password="secure1",
                supplier_profile={
                    "name": "Fake Officer",
                    "phone": "+919876543210",
                    "village": "Example",
                    "taluk_cluster": "TC_DHARMAPURI",
                },
            )
