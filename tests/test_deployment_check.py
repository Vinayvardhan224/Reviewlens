"""
Unit tests for ReviewLens Deployment Verification Script (scripts/check_deployment.py).
"""

import unittest
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from check_deployment import (
    check_pwa_config,
    check_manifest,
    check_requirements_consistency,
    check_git_untracked_secrets,
    check_for_leaked_secrets,
    check_readme_test_count,
    check_no_placeholder_user_strings,
    check_docs_links,
    check_open_graph_tags,
    main
)


class TestDeploymentCheck(unittest.TestCase):

    def test_pwa_config_passes(self):
        self.assertTrue(check_pwa_config())

    def test_manifest_passes(self):
        self.assertTrue(check_manifest())

    def test_requirements_consistency_passes(self):
        self.assertTrue(check_requirements_consistency())

    def test_git_untracked_secrets_passes(self):
        self.assertTrue(check_git_untracked_secrets())

    def test_no_leaked_secrets_passes(self):
        self.assertTrue(check_for_leaked_secrets())

    def test_readme_test_count_passes(self):
        self.assertTrue(check_readme_test_count())

    def test_readme_test_count_falls_back_to_ast_without_runtime_deps(self):
        fake_loader = MagicMock()
        fake_loader.errors = ["ModuleNotFoundError: No module named 'streamlit'"]
        fake_suite = MagicMock()
        fake_suite.countTestCases.return_value = 57
        fake_loader.discover.return_value = fake_suite
        with patch("check_deployment.unittest.TestLoader", return_value=fake_loader):
            self.assertTrue(check_readme_test_count())

    def test_no_placeholder_user_strings_passes(self):
        self.assertTrue(check_no_placeholder_user_strings())

    def test_docs_links_passes(self):
        self.assertTrue(check_docs_links())

    def test_open_graph_tags_passes(self):
        self.assertTrue(check_open_graph_tags())

    def test_main_exits_zero(self):
        self.assertEqual(main(), 0)


if __name__ == "__main__":
    unittest.main()
