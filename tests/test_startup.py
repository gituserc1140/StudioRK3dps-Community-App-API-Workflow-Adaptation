"""Startup checks that do not require API keys or Streamlit secrets."""

import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]


class StartupWithoutSecretsTests(unittest.TestCase):
    def _run(self, filename):
        app = AppTest.from_file(str(ROOT / filename), default_timeout=30)
        app.run()
        self.assertFalse(app.exception, msg=str(app.exception))
        self.assertEqual(len(app.error), 0)
        titles = [item.value for item in app.title]
        self.assertTrue(titles, "App rendered no title")
        self.assertIn("StudioRK3dps", titles[0])
        return app

    def test_streamlit_app_starts_without_secrets(self):
        app = self._run("streamlit_app.py")
        warnings = [item.value for item in app.warning]
        self.assertTrue(
            any("Cohere key not found" in text for text in warnings),
            warnings,
        )

    def test_app_py_starts_without_secrets(self):
        self._run("app.py")

    def test_missing_secrets_return_none(self):
        import streamlit_app

        self.assertIsNone(streamlit_app.get_api_key("OPENAI_API_KEY"))
        self.assertIsNone(streamlit_app.get_cohere_api_key())


if __name__ == "__main__":
    unittest.main()
