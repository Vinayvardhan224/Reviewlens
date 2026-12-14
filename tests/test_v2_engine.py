import unittest

from unittest.mock import patch

from fastapi.testclient import TestClient

import api
from modules.aspect_analysis import extract_aspects_from_sentence
from reviewlens.v2_auth import (
    v2_complete_forgot_password,
    v2_guest_session,
    v2_login,
    v2_start_forgot_password,
    v2_start_signup,
    v2_verify_signup,
)
from reviewlens.v2_engine import analyze_deep, ask_product_semantic


class TestReviewLensV2Engine(unittest.TestCase):
    def test_analyze_deep_contrastive_and_perturbation(self):
        text = "The battery life is great, but the camera autofocus is not good."
        res = analyze_deep(text=text, rating=3.0, category="Smartphones")
        self.assertIn("models", res)
        self.assertGreaterEqual(len(res["models"]), 1)
        self.assertGreaterEqual(len(res["clauses"]), 2)
        self.assertGreater(len(res["dependency_graph"]["nodes"]), 0)
        self.assertGreater(len(res["dependency_graph"]["arcs"]), 0)
        self.assertIn("authenticity", res)
        self.assertGreaterEqual(len(res["authenticity"]["stylometry"]), 5)

        # Toggle word perturbation by disabling negative tokens
        not_indices = [t["idx"] for t in res["tokens"] if t["text"].lower() in {"not", "good"}]
        perturbed = analyze_deep(
            text=text,
            rating=3.0,
            category="Smartphones",
            disabled_indices=not_indices,
        )
        self.assertEqual(perturbed["disabled_count"], len(not_indices))

    def test_sarcasm_rating_contradiction_alert(self):
        res = analyze_deep(
            text="Oh wonderful! Best purchase ever! Amazing product!",
            rating=1.0,
            category="Smartphones",
        )
        self.assertIsNotNone(res["rating_mismatch"])

    def test_v2_api_health_and_analyze_endpoint(self):
        client = TestClient(api.app)
        ov = client.get("/api/v2/overview")
        self.assertEqual(ov.status_code, 200)
        resp = client.post(
            "/api/v2/analyze-deep",
            json={
                "text": "Solid screen brightness, however speaker audio is muddy.",
                "rating": 3.0,
                "category": "Laptops",
                "disabled_indices": [],
            },
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn("dependency_graph", body)
        self.assertIn("authenticity", body)

        guest = v2_guest_session()
        self.assertTrue(guest["success"])
        self.assertEqual(guest["user"]["auth_method"], "guest")

    def test_v2_auth_otp_lifecycle_and_semantic_qa(self):
        dispatched = []

        def fake_send(email, code):
            dispatched.append((email, code))
            return True

        res = v2_start_signup(
            name="Test Member",
            email="v2test_otp@example.com",
            password="StrongPassword!123",
            confirm_password="StrongPassword!123",
            send_fn=fake_send,
        )
        if res.get("success"):
            self.assertEqual(len(dispatched), 1)
            wrong = v2_verify_signup("v2test_otp@example.com", "000000")
            self.assertFalse(wrong["success"])
        else:
            # Already exists or cooldown from earlier run
            self.assertIn("message", res)

        # Verify MiniLM Semantic Q&A on top product if DB built
        client = TestClient(api.app)
        prods = client.get("/api/v2/products")
        if prods.status_code == 200 and prods.json()["items"]:
            pid = prods.json()["items"][0]["product_id"]
            qa = ask_product_semantic(pid, "How is durability and charging speed?")
            self.assertIn("matches", qa)
            self.assertGreater(len(qa["matches"]), 0)

    def test_v2_forgot_password_otp_flow(self):
        self.assertFalse(v2_start_forgot_password("not-an-email")["success"])

        fake_db = {
            "reset.member@example.com": {
                "name": "Reset Tester",
                "salt": "00" * 16,
                "password_hash": "00" * 32,
                "iterations": 600000,
                "tier": "Verified Member",
                "email_verified": True,
            }
        }
        sent = []

        def fake_send(email, code):
            sent.append((email, code))
            return True

        def fake_get(email):
            return fake_db.get(email)

        def fake_save(email, record):
            fake_db[email] = dict(record)
            return True

        with (
            patch("reviewlens.v2_auth._get_user_record", side_effect=fake_get),
            patch("reviewlens.v2_auth._save_user_record", side_effect=fake_save),
            patch("reviewlens.v2_auth.get_target_cooldown_remaining", return_value=0),
            patch("reviewlens.v2_auth.check_and_record_dispatch", return_value=(True, "", 60)),
            patch("reviewlens.v2_auth.clear_failed_attempts"),
        ):
            unknown = v2_start_forgot_password("missing.user@example.com", send_fn=fake_send)
            self.assertTrue(unknown["success"])
            self.assertEqual(len(sent), 0)

            started = v2_start_forgot_password("reset.member@example.com", send_fn=fake_send)
            self.assertTrue(started["success"])
            self.assertEqual(len(sent), 1)
            code = sent[0][1]

            bad = v2_complete_forgot_password("reset.member@example.com", "000000", "NewPass!1234", "NewPass!1234")
            self.assertFalse(bad["success"])

            ok = v2_complete_forgot_password("reset.member@example.com", code, "NewPass!1234", "NewPass!1234")
            self.assertTrue(ok["success"])

            logged = v2_login("reset.member@example.com", "NewPass!1234")
            self.assertTrue(logged["success"])

        client = TestClient(api.app)
        http_res = client.post("/api/v2/auth/forgot-password", json={"email": "nobody@example.com"})
        self.assertEqual(http_res.status_code, 200)
        self.assertTrue(http_res.json()["success"])

    def test_auto_taxonomy_and_batch_endpoint(self):
        # "Auto" should detect camera, keyboard, and ANC simultaneously without a Category picker
        aspects = extract_aspects_from_sentence(
            "Great camera and tactile keyboard, plus strong ANC!",
            category="Auto",
        )
        self.assertIn("Camera", aspects)
        self.assertIn("Keyboard", aspects)
        self.assertIn("Noise cancellation", aspects)

        client = TestClient(api.app)
        batch_res = client.post(
            "/api/v1/analyze-batch",
            json={
                "reviews": [
                    {"rating": 5, "text": "Battery lasts all day and screen looks crisp."},
                    {"rating": 2, "text": "Overheats badly while fast charging."},
                    {"rating": 4, "text": "Comfortable fit and clear microphone for calls."},
                ]
            },
        )
        self.assertEqual(batch_res.status_code, 200)
        body = batch_res.json()
        self.assertEqual(body["total_reviews"], 3)
        self.assertIn("executive_summary", body)
        self.assertIn("strengths", body["executive_summary"])
        self.assertIn("aspect_summaries", body)

        for asset_path in ("/manifest.webmanifest", "/sw.js", "/favicon.svg", "/icons/icon-192.png"):
            asset_res = client.get(asset_path)
            self.assertEqual(asset_res.status_code, 200, f"Expected 200 for {asset_path}")

    def test_email_deliverability_guard_and_existing_upgrade(self):
        from modules.otp_email import _build_email_message, validate_deliverable_email
        from reviewlens.v2_auth import v2_complete_verify_existing, v2_start_verify_existing

        # Typo suggestion before any SMTP send
        ok_typo, msg_typo = validate_deliverable_email("vinay@gmial.com", check_dns=False)
        self.assertFalse(ok_typo)
        self.assertIn("vinay@gmail.com", msg_typo or "")

        # Disposable domain block
        ok_disp, _ = validate_deliverable_email("bot@mailinator.com", check_dns=False)
        self.assertFalse(ok_disp)

        # Branded Sandstone + Copper OTP email template
        mime = _build_email_message("buyer@gmail.com", "482910", purpose="signup")
        html_part = next(p for p in mime.walk() if p.get_content_type() == "text/html").get_payload(decode=True).decode("utf-8")
        self.assertIn("#F4F0E8", html_part)
        self.assertIn("#C2410C", html_part)
        self.assertIn("482910", html_part)

        # Upgrade older unverified account cleanly via OTP
        sent_upgrades = []
        legacy_db = {
            "legacy.buyer@example.com": {
                "name": "Legacy Buyer",
                "email": "legacy.buyer@example.com",
                "salt": "s1",
                "password_hash": "h1",
                "tier": "Member (unverified)",
                "email_verified": False,
            }
        }

        with (
            patch("reviewlens.v2_auth._get_user_record", side_effect=lambda em: legacy_db.get(em)),
            patch("reviewlens.v2_auth._save_user_record", side_effect=lambda em, rec: legacy_db.__setitem__(em, dict(rec)) or True),
            patch("reviewlens.v2_auth.get_target_cooldown_remaining", return_value=0),
            patch("reviewlens.v2_auth.check_and_record_dispatch", return_value=(True, "", 60)),
        ):
            started = v2_start_verify_existing(
                "legacy.buyer@example.com",
                send_fn=lambda to, code: sent_upgrades.append((to, code)) or True,
            )
            self.assertTrue(started["success"])
            self.assertEqual(len(sent_upgrades), 1)

            upgraded = v2_complete_verify_existing("legacy.buyer@example.com", sent_upgrades[0][1])
            self.assertTrue(upgraded["success"])
            self.assertTrue(upgraded["user"]["email_verified"])
            self.assertEqual(upgraded["user"]["tier"], "Verified Member")
            self.assertTrue(bool(legacy_db["legacy.buyer@example.com"].get("email_verified_at")))

    def test_verdict_dealbreakers_workspace_google_and_extension(self):
        import io
        import zipfile
        from urllib.parse import parse_qs, urlparse
        from reviewlens.v2_auth import v2_google_auth_url, v2_google_callback, v2_google_exchange
        from reviewlens.v2_engine import get_v2_workspace, save_v2_workspace, synthesize_buy_verdict

        mock_product = {
            "product_id": "P1",
            "title": "Test Headphones Pro",
            "category": "Audio & Headphones",
            "brand": "Sony",
            "price": 199.0,
            "source_corpus": "test",
            "image_url": "",
            "review_count": 120,
            "avg_rating": 4.5,
            "verified_count": 100,
            "rating_hist": {"5": 80, "4": 25, "3": 5, "2": 5, "1": 5},
            "aspects": {
                "Battery": {"mentions": 30, "positive": 25, "negative": 3, "neutral": 2, "nss": 73.3},
                "Comfort": {"mentions": 15, "positive": 12, "negative": 2, "neutral": 1, "nss": 66.7},
            },
            "sample_reviews": [
                {"rating": 5.0, "verified_purchase": True, "review_text": "Battery lasts all week cleanly."},
                {"rating": 2.0, "verified_purchase": True, "review_text": "Ear cup feels tight and overheating happens."},
            ],
        }
        with (
            patch("reviewlens.v2_engine.get_v2_product_detail", return_value=mock_product),
            patch("reviewlens.v2_engine.list_v2_products", return_value=[]),
        ):
            clean_v = synthesize_buy_verdict("P1")
            self.assertIn(clean_v["action"], ("BUY", "WAIT & CHECK"))
            self.assertTrue(clean_v["passes_rules"])

            flagged_v = synthesize_buy_verdict(
                "P1",
                dealbreakers={"min_rating": 4.8, "banned_keywords": ["overheating"]},
            )
            self.assertEqual(flagged_v["action"], "SKIP")
            self.assertFalse(flagged_v["passes_rules"])
            self.assertGreaterEqual(len(flagged_v["dealbreaker_hits"]), 1)

        # Workspace persistence save & load
        saved = save_v2_workspace(
            user_key="test_ws@example.com",
            saved_items=[{"id": "1", "kind": "review", "title": "Good", "subtitle": "x", "savedAt": "now", "payload": {}}],
            shortlist=["P1"],
            dealbreakers={"min_rating": 4.2, "max_fake_pct": 25, "min_overall_nss": 15, "banned_keywords": ["broken"]},
        )
        loaded = get_v2_workspace("test_ws@example.com")
        self.assertEqual(loaded["shortlist"], ["P1"])
        self.assertEqual(loaded["dealbreakers"]["min_rating"], 4.2)
        self.assertEqual(len(saved["saved_items"]), 1)

        # Google OAuth URL + callback + one-time exchange mock
        with patch("reviewlens.v2_auth.get_secret", side_effect=lambda k, d="": "cid" if "CLIENT" in k else d):
            auth_url = v2_google_auth_url("http://localhost:8000/api/v2/auth/google/callback")
            self.assertIsNotNone(auth_url)
            state_val = parse_qs(urlparse(auth_url or "").query)["state"][0]

            class _FakeResp:
                def __init__(self, code, data):
                    self.status_code = code
                    self._data = data
                def json(self):
                    return self._data

            with (
                patch("reviewlens.v2_auth.httpx.post", return_value=_FakeResp(200, {"access_token": "tok"})),
                patch(
                    "reviewlens.v2_auth.httpx.get",
                    return_value=_FakeResp(200, {"email": "guser@example.com", "email_verified": True, "name": "Google Shopper"}),
                ),
                patch("reviewlens.v2_auth._get_user_record", return_value=None),
                patch("reviewlens.v2_auth._save_user_record", return_value=True),
            ):
                cb = v2_google_callback("authcode", state_val, "http://localhost:8000/api/v2/auth/google/callback")
                self.assertTrue(cb["success"])
                ex = v2_google_exchange(cb["exchange_token"])
                self.assertTrue(ex["success"])
                self.assertEqual(ex["user"]["auth_method"], "google")
                self.assertTrue(ex["user"]["email_verified"])

        # Chrome/Edge Extension zip download
        client = TestClient(api.app)
        zip_res = client.get("/api/v2/extension.zip")
        self.assertEqual(zip_res.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(zip_res.content), "r") as zf:
            names = zf.namelist()
            self.assertIn("reviewlens-extension/manifest.json", names)
            self.assertIn("reviewlens-extension/popup.js", names)

    def test_signed_cookie_workspace_auth_and_smart_parser(self):
        from reviewlens.v2_auth import SESSION_COOKIE_NAME, issue_session_token, verify_session_token
        from reviewlens.v2_engine import parse_raw_reviews_blob

        # 1. Token signing & tampering check
        user = {
            "identifier": "cookie.buyer@example.com",
            "display_name": "Cookie Buyer",
            "tier": "Verified Member",
            "auth_method": "email_password",
            "email_verified": True,
        }
        tok = issue_session_token(user)
        parsed_tok = verify_session_token(tok)
        self.assertIsNotNone(parsed_tok)
        self.assertEqual(parsed_tok["identifier"], "cookie.buyer@example.com")
        self.assertIsNone(verify_session_token(tok + "tampered"))

        # 2. HTTP workspace access control (401 without cookie, 403 mismatch, 200 owner)
        client = TestClient(api.app)
        unauth = client.get("/api/v2/workspace", params={"user_key": "cookie.buyer@example.com"})
        self.assertEqual(unauth.status_code, 401)

        client.cookies.set(SESSION_COOKIE_NAME, tok)
        forbidden = client.get("/api/v2/workspace", params={"user_key": "someone.else@example.com"})
        self.assertEqual(forbidden.status_code, 403)

        owner_ok = client.put(
            "/api/v2/workspace",
            json={
                "user_key": "cookie.buyer@example.com",
                "saved_items": [],
                "shortlist": ["B001"],
                "dealbreakers": {"min_rating": 4.0},
            },
        )
        self.assertEqual(owner_ok.status_code, 200)
        self.assertEqual(owner_ok.json()["shortlist"], ["B001"])

        me_res = client.get("/api/v2/auth/me")
        self.assertEqual(me_res.status_code, 200)
        self.assertTrue(me_res.json()["authenticated"])

        # 3. Smart store-page parser (Amazon & Flipkart raw copy-paste)
        amz_raw = (
            "5.0 out of 5 stars\nAwesome ANC headphones\n"
            "Reviewed in India on 10 March 2026\nVerified Purchase\n"
            "Battery lasts over 35 hours and sound is crisp.\nHelpful\n\n"
            "2.0 out of 5 stars\nOverheats quickly\n"
            "Reviewed in the United States on 5 February 2026\nVerified Purchase\n"
            "Right earcup gets warm during USB-C charging.\n3 people found this helpful\nReport\n"
        )
        amz_parsed = parse_raw_reviews_blob(amz_raw)
        self.assertEqual(amz_parsed["detected_format"], "Amazon copy-paste")
        self.assertEqual(len(amz_parsed["items"]), 2)
        self.assertEqual(amz_parsed["items"][0]["rating"], 5.0)

        parse_ep = client.post("/api/v2/parse-reviews", json={"raw_text": amz_raw})
        self.assertEqual(parse_ep.status_code, 200)
        self.assertEqual(parse_ep.json()["parsed_count"], 2)

        # 4. Live product fetch endpoint (mocked scraper success & anti-bot fallback)
        with patch(
            "scraper.amazon_scraper.AmazonReviewScraper.scrape_product_reviews",
            return_value=[{"rating": 5.0, "title": "Great", "text": "Crystal clear audio and zero lag.", "verified_purchase": True}],
        ):
            fetch_ok = client.post("/api/v2/fetch-product-reviews", json={"url_or_asin": "https://www.amazon.com/dp/B09XS7JWHH"})
            self.assertEqual(fetch_ok.status_code, 200)
            self.assertTrue(fetch_ok.json()["success"])
            self.assertEqual(fetch_ok.json()["asin"], "B09XS7JWHH")

        with patch("scraper.amazon_scraper.AmazonReviewScraper.scrape_product_reviews", return_value=[]):
            fetch_blk = client.post("/api/v2/fetch-product-reviews", json={"url_or_asin": "B09XS7JWHH"})
            self.assertEqual(fetch_blk.status_code, 200)
            self.assertFalse(fetch_blk.json()["success"])
            self.assertIn("Smart Paste", fetch_blk.json()["message"])


if __name__ == "__main__":
    unittest.main()
