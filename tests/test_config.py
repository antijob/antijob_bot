import os
import tempfile
import unittest
from unittest.mock import patch

from antijob_bot.config import Config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.config = Config()

    def test_reads_environment_variable(self):
        with patch.dict(os.environ, {"EXAMPLE_SETTING": "value"}):
            self.assertEqual(self.config.EXAMPLE_SETTING, "value")

    def test_reads_secret_file_and_strips_whitespace(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as secret:
            secret.write("  secret-value\n")
            secret.flush()
            with patch.dict(os.environ, {"EXAMPLE_SETTING_FILE": secret.name}):
                self.assertEqual(self.config.EXAMPLE_SETTING, "secret-value")

    def test_missing_setting_raises_attribute_error(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(AttributeError, "MISSING_SETTING"):
                self.config.MISSING_SETTING

    def test_admin_ids_are_parsed_as_integers(self):
        with patch.dict(os.environ, {"ADMINS": "12,34"}):
            self.assertEqual(self.config.get_admin_ids(), {12, 34})
