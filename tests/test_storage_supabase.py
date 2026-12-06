"""Tests for optional Supabase persistence (mocked PostgREST) and JsonStore fallback."""

import json
import logging
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import requests
import streamlit as st

from modules import auth, otp_manager, saved_analyses
from modules.storage import (
    JsonAnalysisStore,
    JsonUserStore,
    SupabaseAnalysisStore,
    SupabaseUserStore,
    get_analysis_store,
    get_storage_backend_status,
    get_user_store,
)


def _mock_response(status_code: int = 200, payload=None):
    resp = mock.MagicMock()
    resp.status_code = status_code
    resp.json.return_value = payload if payload is not None else []
    return resp


class TestStorageAndSupabase(unittest.TestCase):
    """Verify UserStore/AnalysisStore selection, Supabase REST calls, fallback, and key privacy."""

    def setUp(self):
        os.environ["TESTING"] = "1"
        os.environ["REVIEWLENS_DEMO_MODE"] = "0"
        st.session_state.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self.tmp.name)
        self.users_file = self.tmp_dir / "users.json"
        self.lockouts_file = self.tmp_dir / "auth_lockouts.json"
        self.analyses_file = self.tmp_dir / "saved_analyses.json"
        self.orig_users = auth.USER_DB_PATH
        self.orig_lockouts = otp_manager.AUTH_LOCKOUTS_FILE
        self.orig_analyses = saved_analyses.SAVED_ANALYSES_PATH
        auth.USER_DB_PATH = self.users_file
        otp_manager.AUTH_LOCKOUTS_FILE = self.lockouts_file
        saved_analyses.SAVED_ANALYSES_PATH = self.analyses_file

    def tearDown(self):
        auth.USER_DB_PATH = self.orig_users
        otp_manager.AUTH_LOCKOUTS_FILE = self.orig_lockouts
        saved_analyses.SAVED_ANALYSES_PATH = self.orig_analyses
        self.tmp.cleanup()

    def test_store_selection_with_and_without_secrets(self):
        with mock.patch("modules.storage.get_secret", return_value=""):
            self.assertIsInstance(get_user_store(), JsonUserStore)
            self.assertIsInstance(get_analysis_store(), JsonAnalysisStore)
            self.assertEqual(get_storage_backend_status()["mode"], "Local file (temporary)")

        sec = {
            "SUPABASE_URL": "https://demo-proj.supabase.co",
            "SUPABASE_SERVICE_KEY": "sb_secret_" + "x" * 24,
        }
        with mock.patch("modules.storage.get_secret", side_effect=lambda k, d="": sec.get(k, d)):
            self.assertIsInstance(get_user_store(), SupabaseUserStore)
            self.assertIsInstance(get_analysis_store(), SupabaseAnalysisStore)
            self.assertEqual(get_storage_backend_status()["mode"], "Supabase")

    def test_supabase_user_create_read_duplicate_and_lockout(self):
        sec = {
            "SUPABASE_URL": "https://demo-proj.supabase.co",
            "SUPABASE_SERVICE_KEY": "sb_secret_" + "y" * 24,
        }
        fake_rows = {}

        def fake_req(method, url, params=None, json=None, headers=None, timeout=None):
            if url.endswith("/users") and method == "GET":
                em = (params or {}).get("email", "")
                if em.startswith("eq."):
                    key = em[3:]
                    return _mock_response(200, [fake_rows[key]] if key in fake_rows else [])
                return _mock_response(200, list(fake_rows.values()))
            if url.endswith("/users") and method == "POST":
                fake_rows[json["email"]] = dict(json)
                return _mock_response(201, [json])
            if url.endswith("/users") and method == "PATCH":
                key = (params or {}).get("email", "")[3:]
                if key in fake_rows:
                    fake_rows[key].update(json or {})
                return _mock_response(200, [])
            return _mock_response(404, [])

        codes = []
        send_fn = lambda _em, code: codes.append(code) or True

        with mock.patch("modules.storage.get_secret", side_effect=lambda k, d="": sec.get(k, d)), \
             mock.patch("modules.storage.requests.request", side_effect=fake_req):
            reg1 = auth.register_user("Alice", "alice@example.com", "StrongPass!1", "StrongPass!1", send_fn=send_fn)
            self.assertTrue(reg1["success"])
            self.assertTrue(reg1.get("requires_verification"))
            self.assertNotIn("alice@example.com", fake_rows)
            comp = auth.complete_user_registration(codes[-1])
            self.assertTrue(comp["success"])
            self.assertIn("alice@example.com", fake_rows)

            reg_dup = auth.register_user("Alice Two", "alice@example.com", "StrongPass!1", "StrongPass!1", send_fn=send_fn)
            self.assertFalse(reg_dup["success"])
            self.assertIn("already exists", reg_dup["message"])

            for _ in range(5):
                fails, locked_until = otp_manager.record_failed_attempt("alice@example.com")
            self.assertEqual(fails, 5)
            self.assertGreater(locked_until, 0.0)
            self.assertEqual(fake_rows["alice@example.com"]["lockout_fails"], 5)

            otp_manager.clear_failed_attempts("alice@example.com")
            self.assertEqual(fake_rows["alice@example.com"]["lockout_fails"], 0)

    def test_supabase_saved_analyses_crud(self):
        sec = {
            "SUPABASE_URL": "https://demo-proj.supabase.co",
            "SUPABASE_SERVICE_KEY": "sb_secret_" + "z" * 24,
        }
        fake_items = {}

        def fake_req(method, url, params=None, json=None, headers=None, timeout=None):
            if url.endswith("/saved_analyses") and method == "POST":
                fake_items[json["id"]] = dict(json)
                return _mock_response(201, [json])
            if url.endswith("/saved_analyses") and method == "GET":
                em = (params or {}).get("email", "")[3:]
                rows = [v for v in fake_items.values() if v["email"] == em]
                return _mock_response(200, rows)
            if url.endswith("/saved_analyses") and method == "PATCH":
                item_id = (params or {}).get("id", "")[3:]
                if item_id in fake_items:
                    fake_items[item_id].update(json or {})
                    return _mock_response(200, [fake_items[item_id]])
                return _mock_response(200, [])
            if url.endswith("/saved_analyses") and method == "DELETE":
                item_id = (params or {}).get("id", "")[3:]
                removed = fake_items.pop(item_id, None)
                return _mock_response(200, [removed] if removed else [])
            return _mock_response(404, [])

        user = {"authenticated": True, "is_guest": False, "identifier": "alice@example.com"}
        payload = saved_analyses.build_saved_payload(
            title="Cloud Run 1",
            source_type="product",
            source="Galaxy S24",
            counts={"reviews": 10, "positive": 7, "negative": 2, "neutral": 1},
            nss=50.0,
        )
        with mock.patch("modules.storage.get_secret", side_effect=lambda k, d="": sec.get(k, d)), \
             mock.patch("modules.storage.requests.request", side_effect=fake_req):
            rec = saved_analyses.save_analysis(user, payload)
            listed = saved_analyses.list_analyses(user)
            self.assertEqual(len(listed), 1)
            self.assertEqual(listed[0]["title"], "Cloud Run 1")

            self.assertTrue(saved_analyses.rename_analysis(user, rec["id"], "Renamed Cloud Run"))
            self.assertEqual(saved_analyses.list_analyses(user)[0]["title"], "Renamed Cloud Run")

            self.assertTrue(saved_analyses.delete_analysis(user, rec["id"]))
            self.assertEqual(saved_analyses.list_analyses(user), [])

    def test_fallback_to_json_on_timeout_and_500_without_leaking_secret(self):
        secret_key = "sb_service_TOP_SECRET_VALUE_999999"
        sec = {
            "SUPABASE_URL": "https://demo-proj.supabase.co",
            "SUPABASE_SERVICE_KEY": secret_key,
        }
        codes = []
        send_fn = lambda _em, code: codes.append(code) or True
        with mock.patch("modules.storage.get_secret", side_effect=lambda k, d="": sec.get(k, d)), \
             mock.patch("modules.storage.requests.request", side_effect=requests.Timeout("timed out")), \
             self.assertLogs("modules.storage", level=logging.WARNING) as cm:
            reg = auth.register_user("Fallback User", "fb@example.com", "StrongPass!1", "StrongPass!1", send_fn=send_fn)
            self.assertTrue(reg["success"])
            comp = auth.complete_user_registration(codes[-1])
            self.assertTrue(comp["success"])
            self.assertTrue(self.users_file.exists())
            self.assertTrue(st.session_state.get("rl_storage_fallback_notice"))
            status = get_storage_backend_status()
            self.assertEqual(status["mode"], "Local file (temporary)")
            self.assertTrue(status["fallback_active"])
            logs_joined = "\n".join(cm.output)
            self.assertNotIn(secret_key, logs_joined)
            self.assertNotIn(secret_key, json.dumps(status))

        with mock.patch("modules.storage.get_secret", side_effect=lambda k, d="": sec.get(k, d)), \
             mock.patch("modules.storage.requests.request", return_value=_mock_response(500, {"err": "down"})), \
             self.assertLogs("modules.storage", level=logging.WARNING):
            user = {"authenticated": True, "is_guest": False, "identifier": "fb@example.com"}
            rec = saved_analyses.save_analysis(
                user,
                saved_analyses.build_saved_payload("Temp Save", "live_text", "Live", {"reviews": 1, "positive": 1}, 80.0),
            )
            self.assertTrue(rec["id"].startswith("sa_"))
            self.assertEqual(len(saved_analyses.list_analyses(user)), 1)


if __name__ == "__main__":
    unittest.main()
