"""Mocked tests for the Comfy compatibility client. No paid calls."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import comfy_client
from comfy_client import (
    STABLE_FAST_3D_URL,
    STABLE_IMAGE_CORE_URL,
    describe_comfy_http_error,
    format_comfy_error,
    generate_image_core,
    generate_stable_fast_3d,
    resolve_api_key,
)


GLB = b"glTF" + b"\x02\x00\x00\x00" + b"\x00" * 32
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
BANNED_HOST = "api.stability." + "ai"


def _response(status, *, json_body=None, body=b"", headers=None):
    response = Mock()
    response.status_code = status
    response.ok = 200 <= status < 300
    response.headers = headers or {}
    if json_body is not None:
        response.json.return_value = json_body
        response.text = json.dumps(json_body)
        response.content = response.text.encode()
    else:
        response.json.side_effect = ValueError("not json")
        raw = body if isinstance(body, bytes) else body.encode()
        response.content = raw
        response.text = raw.decode(errors="replace")
    return response


class ResolveKeyTests(unittest.TestCase):
    def test_prefers_comfy_api_key(self):
        key, source = resolve_api_key(
            {"COMFY_API_KEY": " primary ", "COMFY_UI_API": "fallback"}
        )
        self.assertEqual((key, source), ("primary", "COMFY_API_KEY"))

    def test_falls_back_to_comfy_ui_api(self):
        key, source = resolve_api_key({"COMFY_UI_API": " fallback "})
        self.assertEqual((key, source), ("fallback", "COMFY_UI_API"))

    def test_blank_values_count_as_unset(self):
        self.assertEqual(resolve_api_key({"COMFY_API_KEY": "  ", "COMFY_UI_API": ""}), ("", ""))


class ErrorMessageTests(unittest.TestCase):
    def test_insufficient_credits_mentions_comfy_balance(self):
        message = describe_comfy_http_error(402, "payment_required", "insufficient_credits")
        self.assertIn("HTTP 402", message)
        self.assertIn("Comfy credits", message)
        self.assertIn("do not transfer", message)

    def test_unauthorized_points_at_comfy_key(self):
        message = describe_comfy_http_error(401, "unauthorized", "bad token")
        self.assertIn("COMFY_API_KEY", message)
        self.assertIn("401", message)

    def test_rate_limit_includes_retry_after(self):
        message = describe_comfy_http_error(429, "rate_limit_exceeded", "", "12")
        self.assertIn("12", message)
        self.assertIn("429", message)

    def test_error_body_cannot_leak_the_key(self):
        secret = "comfyui-live-key-value"
        response = _response(
            500,
            json_body={"name": "internal_error", "errors": [f"echo Bearer {secret}"]},
        )
        message = format_comfy_error(response, secret)
        self.assertNotIn(secret, message)
        self.assertIn("[redacted]", message)


class Generate3DTests(unittest.TestCase):
    def test_missing_key_does_not_call_the_network(self):
        with patch("comfy_client.requests.post") as post:
            with self.assertRaises(ValueError) as caught:
                generate_stable_fast_3d("subject.png", "  ")
        post.assert_not_called()
        self.assertIn("COMFY_API_KEY", str(caught.exception))

    def test_posts_multipart_to_compatibility_host_and_returns_glb(self):
        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "subject.png"
            image_path.write_bytes(b"\x89PNG fake")
            response = _response(200, body=GLB, headers={"content-type": "model/gltf-binary"})
            with patch("comfy_client.requests.post", return_value=response) as post:
                body = generate_stable_fast_3d(
                    image_path,
                    "comfy-key",
                    texture_resolution="1024",
                    foreground_ratio=0.85,
                    remesh="none",
                    vertex_count=-1,
                )
        self.assertEqual(body, GLB)
        self.assertEqual(post.call_args.args[0], STABLE_FAST_3D_URL)
        self.assertNotIn(BANNED_HOST, post.call_args.args[0])
        headers = post.call_args.kwargs["headers"]
        self.assertEqual(headers["Authorization"], "Bearer comfy-key")
        self.assertEqual(headers["Accept"], "model/gltf-binary")
        self.assertEqual(post.call_args.kwargs["data"]["vertex_count"], "-1")

    def test_http_402_raises_credit_message_without_the_key(self):
        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "subject.png"
            image_path.write_bytes(b"png")
            response = _response(
                402,
                json_body={"id": "req", "name": "payment_required", "errors": ["insufficient_credits"]},
            )
            with patch("comfy_client.requests.post", return_value=response):
                with self.assertRaises(RuntimeError) as caught:
                    generate_stable_fast_3d(image_path, "comfy-secret")
        message = str(caught.exception)
        self.assertIn("402", message)
        self.assertNotIn("comfy-secret", message)


class GenerateImageTests(unittest.TestCase):
    def test_missing_key_does_not_call_the_network(self):
        with patch("comfy_client.requests.post") as post:
            with self.assertRaises(ValueError):
                generate_image_core("a holly figurine", "")
        post.assert_not_called()

    def test_posts_prompt_and_returns_png(self):
        response = _response(200, body=PNG, headers={"content-type": "image/png"})
        with patch("comfy_client.requests.post", return_value=response) as post:
            body = generate_image_core("a holly figurine", "comfy-key")
        self.assertEqual(body, PNG)
        self.assertEqual(post.call_args.args[0], STABLE_IMAGE_CORE_URL)
        self.assertEqual(post.call_args.kwargs["data"]["prompt"], "a holly figurine")
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer comfy-key")

    def test_http_401_raises_clear_message(self):
        response = _response(401, json_body={"name": "unauthorized", "errors": ["bad key"]})
        with patch("comfy_client.requests.post", return_value=response):
            with self.assertRaises(RuntimeError) as caught:
                generate_image_core("a holly figurine", "comfy-secret")
        self.assertIn("401", str(caught.exception))
        self.assertNotIn("comfy-secret", str(caught.exception))


class WiringTests(unittest.TestCase):
    def test_app_uses_comfy_and_not_the_old_stability_host(self):
        app = Path("streamlit_app.py").read_text()
        self.assertIn("get_comfy_api_key", app)
        self.assertIn("generate_stable_fast_3d", app)
        self.assertIn("ComfyUI API key", app)
        self.assertNotIn(BANNED_HOST, app)
        self.assertNotIn("Stability AI API key", app)


if __name__ == "__main__":
    unittest.main()
