"""
Unit tests for ReviewLens Authentication & Identity Module (modules/auth.py).
Verifies:
  1. Default guest state
  2. Google OAuth configuration checks & verified token handling
  3. Mobile SMS OTP phone verification & gateway check
  4. Salted PBKDF2-HMAC-SHA256 password hashing (600,000 iterations)
  5. User registration & input validation
  6. Email & password authentication with transparent legacy upgrade
  7. Account lockout after consecutive failed attempts
  8. Logout session reset
"""

import os
import unittest
from unittest import mock
import hashlib
import secrets
import time
from modules.auth import (
    get_current_user,
    login_with_google,
    login_as_guest,
    send_phone_otp,
    verify_phone_otp,
    logout_user,
    hash_password,
    register_user,
    complete_user_registration,
    request_existing_email_verification,
    complete_existing_email_verification,
    reset_user_password,
    compute_password_strength,
    check_session_timeout,
    authenticate_user,
    is_google_oauth_configured,
    _get_native_oidc_provider,
    is_sms_configured,
    PBKDF2_ITERATIONS,
    _load_user_db,
    _save_user_db,
    render_auth_interface
)
from modules.otp_email import send_forgot_password_otp, verify_email_otp


class TestAuthModule(unittest.TestCase):

    def setUp(self):
        os.environ["TESTING"] = "1"
        import streamlit as st
        st.session_state["user_profile"] = {
            "authenticated": False,
            "auth_method": None,
            "identifier": None,
            "display_name": "Guest Shopper",
            "avatar_letter": "G",
            "tier": "Guest Explorer",
            "tier_badge": "⚪ Guest",
            "member_since": "2026",
            "saved_comparisons": [],
            "custom_presets": {}
        }
        st.session_state.pop("pending_phone_auth", None)
        st.session_state.pop("auth_rate_limits", None)

    def tearDown(self):
        pass

    def test_default_guest_state(self):
        user = get_current_user()
        self.assertFalse(user["authenticated"])
        self.assertEqual(user["display_name"], "Guest Shopper")

    def test_pbkdf2_hash_parameters(self):
        # OWASP recommended iterations for SHA-256 is >= 600,000
        self.assertGreaterEqual(PBKDF2_ITERATIONS, 600_000)
        salt = secrets.token_hex(16)
        h1 = hash_password("MySecurePassword123", salt)
        h2 = hash_password("MySecurePassword123", salt)
        h3 = hash_password("DifferentPassword123", salt)
        self.assertEqual(h1, h2)
        self.assertNotEqual(h1, h3)
        self.assertEqual(len(h1), 64)  # SHA-256 output length

    def test_register_and_authenticate_user(self):
        import streamlit as st
        unique_email = f"user_{secrets.token_hex(4)}@testdomain.com"
        captured_otp = []
        def mock_send(email, code):
            captured_otp.append(code)
            return True

        reg_res = register_user("Dr. Evelyn Reed", unique_email, "StrongPassword@123", "StrongPassword@123", send_fn=mock_send)
        self.assertTrue(reg_res["success"])
        self.assertTrue(reg_res.get("requires_verification"))
        self.assertTrue(len(captured_otp) > 0)

        # SECURITY VERIFICATION: Plaintext password must never be in session state
        pending = st.session_state.get("pending_registration")
        self.assertIsNotNone(pending)
        self.assertNotIn("password", pending)
        self.assertIn("password_hash", pending)
        self.assertIn("salt", pending)

        # Complete registration with OTP
        comp_res = complete_user_registration(captured_otp[0])
        self.assertTrue(comp_res["success"])
        self.assertEqual(comp_res["user"]["display_name"], "Dr. Evelyn Reed")

        # Verify authentication
        auth_res = authenticate_user(unique_email, "StrongPassword@123")
        self.assertTrue(auth_res["success"])
        self.assertIn("Dr. Evelyn Reed", auth_res["message"])
        self.assertTrue(get_current_user()["authenticated"])

    def test_invalid_password_and_lockout(self):
        import streamlit as st
        unique_email = f"user_{secrets.token_hex(4)}@testdomain.com"
        captured_otp = []
        def mock_send(email, code):
            captured_otp.append(code)
            return True

        register_user("Lockout Test", unique_email, "TargetPass@123", "TargetPass@123", send_fn=mock_send)
        complete_user_registration(captured_otp[0])

        # 4 failed attempts with uniform error message (anti-enumeration)
        for _ in range(4):
            res = authenticate_user(unique_email, "WrongPassword!")
            self.assertFalse(res["success"])
            self.assertEqual("Email or password is incorrect.", res["message"])

        # 5th failed attempt triggers lockout
        res_locked = authenticate_user(unique_email, "WrongPassword!")
        self.assertFalse(res_locked["success"])
        self.assertIn("locked", res_locked["message"].lower())

        # CRITICAL SECURITY CHECK: Clearing session state/cookies must NOT bypass lockout
        st.session_state.clear()
        bypass_attempt = authenticate_user(unique_email, "WrongPassword!")
        self.assertFalse(bypass_attempt["success"])
        self.assertIn("locked", bypass_attempt["message"].lower())

    def test_legacy_hash_auto_migration(self):
        unique_email = f"legacy_{secrets.token_hex(4)}@testdomain.com"
        salt = secrets.token_hex(16)
        # Store single-round legacy SHA-256 hash
        legacy_hash = hashlib.sha256((salt + "LegacyPassword@123").encode("utf-8")).hexdigest()

        db = _load_user_db()
        db[unique_email] = {
            "name": "Legacy User",
            "email": unique_email,
            "salt": salt,
            "password_hash": legacy_hash,
            "created_at": "2024-01-01",
            "tier": "Legacy Member"
        }
        _save_user_db(db)

        # Authenticate with password
        res = authenticate_user(unique_email, "LegacyPassword@123")
        self.assertTrue(res["success"])

        # Verify database was migrated to 600,000-iteration PBKDF2
        updated_db = _load_user_db()
        expected_pbkdf2 = hash_password("LegacyPassword@123", salt, iterations=PBKDF2_ITERATIONS)
        self.assertEqual(updated_db[unique_email]["password_hash"], expected_pbkdf2)

    def test_register_validation_failures(self):
        res1 = register_user("Bob", "bob@example.com", "Password123", "MismatchPass")
        self.assertFalse(res1["success"])
        self.assertIn("do not match", res1["message"])

        # < 8 chars
        res2 = register_user("Bob", "bob@example.com", "1234567", "1234567")
        self.assertFalse(res2["success"])
        self.assertIn("at least 8 characters", res2["message"])

        # Invalid email syntax
        res3 = register_user("Bob", "invalid-email-syntax", "Password123", "Password123")
        self.assertFalse(res3["success"])
        self.assertIn("valid email", res3["message"])

    def test_google_login_verified_token(self):
        profile = login_with_google("analyst@research.org", name="Lead Analyst", verified=True)
        self.assertTrue(profile["authenticated"])
        self.assertEqual(profile["auth_method"], "google")
        self.assertEqual(profile["identifier"], "analyst@research.org")
        self.assertEqual(profile["display_name"], "Lead Analyst")
        self.assertEqual(profile["avatar_letter"], "L")

        # Reject invalid/empty emails without falling back to demo placeholder
        with self.assertRaises(ValueError):
            login_with_google("", verified=True)
        with self.assertRaises(ValueError):
            login_with_google("invalid-address", verified=True)

    def test_native_oidc_provider_detection_and_claims(self):
        secret_map = {
            "auth.redirect_uri": "http://localhost:8501/oauth2callback",
            "auth.cookie_secret": "a" * 64,
            "auth.google.client_id": "123456.apps.googleusercontent.com",
            "auth.google.client_secret": "GOCSPX-realtestsecretvalue",
        }
        with mock.patch("modules.auth.get_secret", side_effect=lambda k, d="": secret_map.get(k, d)):
            self.assertEqual(_get_native_oidc_provider(), "google")
            self.assertTrue(is_google_oauth_configured())

        # Placeholder example credentials must be rejected
        placeholder_map = {
            "auth.redirect_uri": "http://localhost:8501/oauth2callback",
            "auth.cookie_secret": "replace_with_a_secure_random_32_byte_secret_key",
            "auth.google.client_id": "your-google-client-id.apps.googleusercontent.com",
            "auth.google.client_secret": "your-google-client-secret",
        }
        with mock.patch("modules.auth.get_secret", side_effect=lambda k, d="": placeholder_map.get(k, d)):
            self.assertIsNone(_get_native_oidc_provider())
            self.assertFalse(is_google_oauth_configured())

        # email_verified=False claim rejects auto-login
        fake_user = mock.MagicMock(is_logged_in=True, email="unverified@gmail.com", name="NoVerify", email_verified=False)
        with mock.patch("modules.auth.st.user", fake_user, create=True):
            import streamlit as st
            st.session_state["user_profile"] = {"authenticated": False}
            prof = get_current_user()
            self.assertFalse(prof.get("authenticated"))

    def test_phone_otp_dispatch_and_verification(self):
        captured_phone_code = []
        def mock_phone_send(phone, code):
            captured_phone_code.append(code)
            return True

        unique_num = f"555{secrets.randbelow(8999999) + 1000000}"
        res = send_phone_otp("+1", unique_num, send_fn=mock_phone_send)
        self.assertTrue(res["success"])
        self.assertEqual(len(captured_phone_code), 1)
        otp = captured_phone_code[0]
        self.assertEqual(len(otp), 6)

        # Verification with incorrect code
        failed = verify_phone_otp("000000")
        self.assertFalse(failed)

        # Verification with correct code
        success = verify_phone_otp(otp)
        self.assertTrue(success)
        user = get_current_user()
        self.assertTrue(user["authenticated"])
        self.assertEqual(user["auth_method"], "phone")

    def test_password_strength_meter(self):
        self.assertEqual(compute_password_strength("")["score"], 0)
        self.assertEqual(compute_password_strength("short")["label"], "Too Short")
        strong = compute_password_strength("SuperSecret$2026!")
        self.assertIn(strong["label"], ("Strong", "Very Strong"))
        self.assertGreaterEqual(strong["score"], 3)

    def test_reset_user_password(self):
        unique_email = f"reset_{secrets.token_hex(4)}@testdomain.com"
        salt = secrets.token_hex(16)
        db = _load_user_db()
        db[unique_email] = {
            "name": "Reset Target",
            "email": unique_email,
            "salt": salt,
            "password_hash": hash_password("InitialPass@123", salt),
            "created_at": "Nov 2026",
            "tier": "Verified ReviewLens Member",
            "iterations": PBKDF2_ITERATIONS
        }
        _save_user_db(db)

        # Attempting reset without verifying OTP MUST fail
        unverified_res = reset_user_password(unique_email, "UpdatedPass@456", "UpdatedPass@456")
        self.assertFalse(unverified_res["success"])
        self.assertIn("Verification code must be validated", unverified_res["message"])

        # Genuine verified reset flow
        captured_reset = []
        f_res = send_forgot_password_otp(unique_email, send_fn=lambda e, c: captured_reset.append(c) or True)
        self.assertTrue(f_res["success"])
        self.assertEqual(len(captured_reset), 1)

        v_res = verify_email_otp(unique_email, captured_reset[0], purpose="forgot_password")
        self.assertTrue(v_res["success"])

        res = reset_user_password(unique_email, "UpdatedPass@456", "UpdatedPass@456")
        self.assertTrue(res["success"])
        login_res = authenticate_user(unique_email, "UpdatedPass@456")
        self.assertTrue(login_res["success"])

    def test_session_timeout(self):
        login_as_guest()
        import streamlit as st
        st.session_state["auth_last_activity"] = time.time() - 1900
        timed_out = check_session_timeout()
        self.assertTrue(timed_out)
        self.assertFalse(get_current_user()["authenticated"])

    def test_guest_login(self):
        profile = login_as_guest()
        self.assertTrue(profile["authenticated"])
        self.assertEqual(profile["auth_method"], "guest")
        self.assertEqual(profile["display_name"], "Guest Explorer")
        self.assertTrue(get_current_user()["authenticated"])

    def test_logout(self):
        login_as_guest()
        self.assertTrue(get_current_user()["authenticated"])
        logout_user()
        self.assertFalse(get_current_user()["authenticated"])

    def test_direct_registration_path(self):
        """Verifies sign-up without SMTP or Demo Mode refuses registration without creating an account."""
        import streamlit as st
        unique_email = f"nosmtp_{secrets.token_hex(4)}@testdomain.com"
        with mock.patch("modules.auth.is_smtp_configured", return_value=False), \
             mock.patch("modules.auth.is_demo_mode_enabled", return_value=False):
            reg_res = register_user("Alice Direct", unique_email, "StrongPassword@123", "StrongPassword@123")
            self.assertFalse(reg_res["success"])
            self.assertFalse(reg_res.get("requires_verification", False))
            self.assertIn("Email verification isn't set up on this server", reg_res["message"])
            self.assertFalse(get_current_user()["authenticated"])
            self.assertNotIn("pending_registration", st.session_state)
            self.assertIsNone(_load_user_db().get(unique_email))

    def test_signup_otp_enforcement_and_rejections(self):
        """Verifies OTP gating: no pre-OTP login/record, wrong/expired/3-attempt rejections, no plaintext password."""
        import streamlit as st
        from modules.otp_email import EMAIL_OTP_SESSION_KEY, clear_email_otp
        from modules.otp_manager import OTPManager

        st.session_state["compare_tray"] = ["PROD-001"]
        unique_email = f"otpcheck_{secrets.token_hex(4)}@testdomain.com"
        raw_pw = "SuperSecret!Pass#99"
        sent_codes = []

        def mock_send(email, code):
            sent_codes.append((email, code))
            return True

        reg_res = register_user("Evelyn OTP", unique_email, raw_pw, raw_pw, send_fn=mock_send)
        self.assertTrue(reg_res["success"])
        self.assertTrue(reg_res["requires_verification"])
        self.assertEqual(len(sent_codes), 1)
        # Before OTP entry: NOT logged in and NOT saved
        self.assertFalse(get_current_user()["authenticated"])
        self.assertIsNone(_load_user_db().get(unique_email))
        pending = st.session_state["pending_registration"]
        self.assertNotIn(raw_pw, repr(pending))

        # 1. Wrong codes x3 invalidate OTP (3-attempt brute-force lock)
        for idx, wrong in enumerate(("000001", "000002", "000003")):
            bad = complete_user_registration(wrong)
            self.assertFalse(bad["success"])
            self.assertFalse(get_current_user()["authenticated"])
            if idx < 2:
                self.assertIn("Incorrect verification code", bad["message"])
            else:
                self.assertIn("Maximum attempts", bad["message"])
        self.assertIsNone(_load_user_db().get(unique_email))

        # Reset cooldown cleanly and request fresh code for expiry test
        clear_email_otp()
        with mock.patch("modules.otp_email.check_and_record_dispatch", return_value=(True, "", 0)), \
             mock.patch("modules.otp_email.OTPManager.get_cooldown_remaining", return_value=0), \
             mock.patch("modules.otp_email.get_target_cooldown_remaining", return_value=0):
            reg2 = register_user("Evelyn OTP", unique_email, raw_pw, raw_pw, send_fn=mock_send)
            self.assertTrue(reg2["success"])
        st.session_state[EMAIL_OTP_SESSION_KEY]["expires_at"] = time.time() - 5.0
        exp_res = complete_user_registration(sent_codes[-1][1])
        self.assertFalse(exp_res["success"])
        self.assertIn("expired", exp_res["message"].lower())
        self.assertFalse(get_current_user()["authenticated"])

        # Re-issue code and complete successfully
        with mock.patch("modules.otp_email.check_and_record_dispatch", return_value=(True, "", 0)), \
             mock.patch("modules.otp_email.OTPManager.get_cooldown_remaining", return_value=0), \
             mock.patch("modules.otp_email.get_target_cooldown_remaining", return_value=0):
            reg3 = register_user("Evelyn OTP", unique_email, raw_pw, raw_pw, send_fn=mock_send)
            self.assertTrue(reg3["success"])
        ok_res = complete_user_registration(sent_codes[-1][1])
        self.assertTrue(ok_res["success"])
        curr = get_current_user()
        self.assertTrue(curr["authenticated"])
        self.assertEqual(curr["tier"], "Verified Member")
        self.assertIn("Verified Shopper", curr["tier_badge"])
        self.assertIsNotNone(curr.get("email_verified_at"))
        self.assertEqual(curr["saved_comparisons"], ["PROD-001"])
        self.assertNotIn(raw_pw, repr(dict(st.session_state)))
        from modules import audit_logger
        if audit_logger.AUDIT_LOG_PATH.exists():
            recent_log = audit_logger.AUDIT_LOG_PATH.read_text(encoding="utf-8")[-8192:]
            self.assertNotIn(raw_pw, recent_log)
            self.assertNotIn(sent_codes[-1][1], recent_log)
        rec = _load_user_db().get(unique_email)
        self.assertIsNotNone(rec)
        self.assertTrue(rec.get("email_verified"))
        self.assertTrue(bool(rec.get("email_verified_at")))
        OTPManager.clear(EMAIL_OTP_SESSION_KEY)

    def test_demo_mode_signup_code_only_and_cooldown_hourly_cap(self):
        """Verifies demo mode 123456 for new signups, cooldown & 5/hr cap, and non-demo reset blocking."""
        import tempfile
        from pathlib import Path
        import streamlit as st
        from modules import otp_manager
        from modules.otp_email import EMAIL_OTP_SESSION_KEY, send_email_otp, clear_email_otp

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_limits = Path(tmpdir) / "otp_rate_limits.json"
            unique_email = f"demo_{secrets.token_hex(4)}@testdomain.com"
            clear_email_otp()

            with mock.patch.object(otp_manager, "RATE_LIMITS_FILE", tmp_limits), \
                 mock.patch("modules.auth.is_smtp_configured", return_value=False), \
                 mock.patch("modules.otp_email.is_smtp_configured", return_value=False), \
                 mock.patch("modules.auth.is_demo_mode_enabled", return_value=True), \
                 mock.patch("modules.otp_email.is_demo_mode_enabled", return_value=True), \
                 mock.patch("modules.otp_manager.is_demo_mode_enabled", return_value=True):
                reg = register_user("Demo Signup", unique_email, "StrongPass@123", "StrongPass@123")
                self.assertTrue(reg["success"])
                self.assertTrue(reg["requires_verification"])

                # 60s resend cooldown immediately blocks second rapid send
                resend_early = send_email_otp(unique_email, purpose="signup")
                self.assertFalse(resend_early["success"])
                self.assertIn("wait", resend_early["message"].lower())

                # Demo code 123456 completes registration in demo mode
                done = complete_user_registration("123456")
                self.assertTrue(done["success"])
                self.assertTrue(get_current_user()["authenticated"])

                # Demo code 123456 MUST NOT work for password reset on non-demo account
                real_codes = []
                with mock.patch("modules.otp_email.OTPManager.get_cooldown_remaining", return_value=0), \
                     mock.patch("modules.otp_email.get_target_cooldown_remaining", return_value=0):
                    r2 = send_email_otp(unique_email, purpose="forgot_password", send_fn=lambda e, c: real_codes.append(c) or True)
                self.assertTrue(r2["success"])
                if real_codes[0] != "123456":
                    v_blocked = verify_email_otp(unique_email, "123456", purpose="forgot_password")
                    self.assertFalse(v_blocked["success"])

            # Hourly cap check (5 sends/hr max) bypassing per-send cooldown
            with mock.patch.object(otp_manager, "RATE_LIMITS_FILE", tmp_limits):
                cap_email = f"cap_{secrets.token_hex(4)}@testdomain.com"
                for i in range(otp_manager.MAX_SENDS_PER_HOUR):
                    st.session_state.pop(EMAIL_OTP_SESSION_KEY, None)
                    with mock.patch.object(otp_manager, "RESEND_COOLDOWN_SECONDS", 0.0):
                        res = send_email_otp(cap_email, purpose="signup", send_fn=lambda e, c: True)
                        self.assertTrue(res["success"], f"Expected send {i+1} to succeed: {res}")
                st.session_state.pop(EMAIL_OTP_SESSION_KEY, None)
                with mock.patch.object(otp_manager, "RESEND_COOLDOWN_SECONDS", 0.0):
                    blocked = send_email_otp(cap_email, purpose="signup", send_fn=lambda e, c: True)
                self.assertFalse(blocked["success"])
                self.assertIn("hourly", blocked["message"].lower())

    def test_legacy_unverified_account_login_and_upgrade(self):
        """Old account without email_verified_at can log in as Member (unverified) and upgrade via OTP."""
        unique_email = f"oldunv_{secrets.token_hex(4)}@testdomain.com"
        salt = secrets.token_hex(16)
        p_hash = hash_password("LegacyPass@123", salt, iterations=PBKDF2_ITERATIONS)
        db = _load_user_db()
        db[unique_email] = {
            "name": "Legacy Unverified",
            "email": unique_email,
            "salt": salt,
            "password_hash": p_hash,
            "iterations": PBKDF2_ITERATIONS,
            "tier": "Verified Member",
            "email_verified": True,  # missing email_verified_at!
            "created_at": "Nov 2026",
        }
        _save_user_db(db)

        auth_res = authenticate_user(unique_email, "LegacyPass@123")
        self.assertTrue(auth_res["success"])
        curr = get_current_user()
        self.assertTrue(curr["authenticated"])
        self.assertFalse(curr.get("email_verified"))
        self.assertIsNone(curr.get("email_verified_at"))
        self.assertEqual(curr["tier"], "Member (unverified)")

        sent = []
        up_req = request_existing_email_verification(send_fn=lambda e, c: sent.append(c) or True)
        self.assertTrue(up_req["success"])
        up_done = complete_existing_email_verification(sent[0])
        self.assertTrue(up_done["success"])
        upgraded = get_current_user()
        self.assertTrue(upgraded["email_verified"])
        self.assertIsNotNone(upgraded.get("email_verified_at"))
        self.assertEqual(upgraded["tier"], "Verified Member")
        self.assertTrue(bool(_load_user_db()[unique_email].get("email_verified_at")))

    @mock.patch("streamlit.markdown")
    @mock.patch("streamlit.columns")
    @mock.patch("streamlit.button")
    def test_guest_profile_view(self, mock_btn, mock_cols, mock_md):
        """Verifies guest profile displays compact card and does not render landing/hero page."""
        mock_col1 = mock.MagicMock()
        mock_col2 = mock.MagicMock()
        mock_cols.return_value = (mock_col1, mock_col2)
        mock_btn.return_value = False

        login_as_guest()
        curr = get_current_user()
        self.assertTrue(curr["authenticated"])
        self.assertTrue(curr.get("is_guest") or curr.get("auth_method") == "guest")

        render_auth_interface()

        # Gather all markdown html rendered
        md_calls = [c[0][0] for c in mock_md.call_args_list if c[0]]
        full_html = " ".join(str(m) for m in md_calls)

        self.assertIn("You're browsing as a guest", full_html)
        self.assertNotIn("Decide with evidence", full_html)
        self.assertNotIn("How it works", full_html)

        # Check buttons created
        btn_labels = [c[0][0] for c in mock_btn.call_args_list if c[0]]
        self.assertIn("Sign in", btn_labels)
        self.assertIn("Create account", btn_labels)

    def test_smtp_failure_hides_raw_error_and_logs_without_secrets_or_passwords(self):
        """Mocked SMTP failure during sign-up shows friendly message, creates no account, and never logs password/SMTP error."""
        import tempfile
        from pathlib import Path
        import streamlit as st
        from modules import audit_logger

        unique_email = f"smtpfail_{secrets.token_hex(4)}@testdomain.com"
        raw_pw = "UltraSecretPW!88"
        raw_smtp_secret = "AUTH_FAIL_SECRET_SMTP_TOKEN_999"

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_log = Path(tmpdir) / "auth_events.jsonl"
            with mock.patch.object(audit_logger, "AUDIT_LOG_PATH", tmp_log), \
                 mock.patch("modules.auth.is_smtp_configured", return_value=True), \
                 mock.patch("modules.otp_email.is_smtp_configured", return_value=True), \
                 mock.patch("modules.auth.is_demo_mode_enabled", return_value=False), \
                 mock.patch("modules.otp_email.is_demo_mode_enabled", return_value=False), \
                 mock.patch("modules.otp_email.get_secret", side_effect=lambda k, d="": {
                     "SMTP_HOST": "smtp.gmail.com",
                     "SMTP_PORT": "465",
                     "SMTP_USER": "sender@gmail.com",
                     "SMTP_APP_PASSWORD": "abcdefghijklmnop",
                 }.get(k, d)), \
                 mock.patch("modules.otp_email.smtplib.SMTP_SSL", side_effect=OSError(raw_smtp_secret)), \
                 mock.patch("modules.otp_email.smtplib.SMTP", side_effect=OSError(raw_smtp_secret)):
                res = register_user("SMTP Fail", unique_email, raw_pw, raw_pw)

            self.assertFalse(res["success"])
            self.assertFalse(res.get("requires_verification", False))
            self.assertNotIn(raw_smtp_secret, res["message"])
            self.assertNotIn("Traceback", res["message"])
            self.assertNotIn("pending_registration", st.session_state)
            self.assertIsNone(_load_user_db().get(unique_email))
            self.assertFalse(get_current_user()["authenticated"])
            if tmp_log.exists():
                log_text = tmp_log.read_text(encoding="utf-8")
                self.assertNotIn(raw_pw, log_text)
                self.assertNotIn(raw_smtp_secret, log_text)
                self.assertNotIn(unique_email, log_text)

    def test_signup_ui_screen_masked_email_resend_and_wrong_email_go_back(self):
        """AppTest verifies Step B sign-up screen shows masked email prompt, resend, and Wrong email? Go back clears state."""
        from pathlib import Path
        from streamlit.testing.v1 import AppTest

        app_path = str(Path(__file__).resolve().parent.parent / "app.py")
        at = AppTest.from_file(app_path, default_timeout=45)
        at.session_state["intro_done"] = True
        at.session_state["auth_mode"] = "signup"
        at.session_state["pending_registration"] = {
            "name": "UI Tester",
            "email": "uicheck@example.com",
            "salt": "00" * 16,
            "password_hash": "hashval",
        }
        at.run()

        self.assertEqual(len(at.exception), 0)
        md_all = " ".join(m.value for m in at.markdown)
        self.assertIn("Enter the 6-digit code sent to", md_all)
        self.assertIn("ui***@example.com", md_all)
        btn_keys = [b.key for b in at.button]
        self.assertIn("btn_verify_registration", btn_keys)
        self.assertIn("btn_reg_back_edit", btn_keys)

        # Click "Wrong email? Go back" -> clears pending_registration
        next(b for b in at.button if b.key == "btn_reg_back_edit").click()
        at.run()
        self.assertEqual(len(at.exception), 0)
        self.assertNotIn("pending_registration", at.session_state)


if __name__ == "__main__":
    unittest.main()
