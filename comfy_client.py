"""Comfy Org client for Stable Fast 3D and Stable Image Core.

Uses Comfy's Stability compatibility API at https://stability.comfy.org, the same
approach as the StudioRK3dps cron app. The request shape stays multipart and the
3D call still returns a GLB body. Native Comfy Router needs a signed asset URL
and returns a download link instead of the file.

Key order: COMFY_API_KEY, then COMFY_UI_API. Old Stability keys are not used.
"""

from __future__ import annotations

import mimetypes
import os
import re
from pathlib import Path

import requests


COMPAT_BASE_URL = "https://stability.comfy.org"
STABLE_FAST_3D_URL = f"{COMPAT_BASE_URL}/v2beta/3d/stable-fast-3d"
STABLE_IMAGE_CORE_URL = f"{COMPAT_BASE_URL}/v2beta/stable-image/generate/core"
KEY_SOURCES = ("COMFY_API_KEY", "COMFY_UI_API")

MISSING_KEY_MESSAGE = (
    "Set COMFY_API_KEY to a ComfyUI API key. "
    "Create the key at https://platform.comfy.org and add credits in that workspace. "
    "COMFY_UI_API is accepted as a fallback. An old Stability API key will not work."
)


def resolve_api_key(environ: dict | None = None) -> tuple[str, str]:
    """Return (key, source_name). Source is empty when no key is configured."""
    env = os.environ if environ is None else environ
    for name in KEY_SOURCES:
        value = (env.get(name) or "").strip()
        if value:
            return value, name
    return "", ""


def describe_comfy_http_error(
    status: int,
    name: str = "",
    detail: str = "",
    retry_after: str = "",
    action: str = "generation",
) -> str:
    """User-facing message for a Stability-shaped error from the compatibility API."""
    label = name or "error"
    extra = f" Details: {detail}" if detail else ""
    wait = f" Retry after {retry_after} seconds." if retry_after else ""

    if status == 402 or name == "payment_required":
        return (
            f"Comfy credits are insufficient for this {action} (HTTP 402 payment_required). "
            "Add credits in the Comfy workspace that owns this API key. "
            "Stability credits do not transfer."
            + extra
        )
    if status == 401 or name == "unauthorized":
        return (
            "Comfy rejected the API key (HTTP 401 unauthorized). "
            "Set COMFY_API_KEY to a ComfyUI API key from https://platform.comfy.org. "
            "An old Stability API key will not work."
            + extra
        )
    if status == 403 and name == "content_moderation":
        return (
            "Comfy rejected the request under its content policy (HTTP 403 content_moderation)."
            + extra
        )
    if status == 403 or name == "forbidden":
        return f"Comfy refused the request (HTTP 403 {label})." + extra
    if status == 422 or name == "invalid_request":
        return f"Comfy rejected the request as invalid (HTTP 422 {label})." + extra
    if status == 400 or name == "bad_request":
        return f"Comfy rejected the request (HTTP 400 {label})." + extra
    if status == 404 or name == "not_found":
        return f"Comfy could not find the requested model (HTTP 404 {label})." + extra
    if status == 406:
        return "Comfy could not return the result in the requested format (HTTP 406)." + extra
    if status == 413 or name == "payload_too_large":
        return f"The request is too large for Comfy (HTTP 413 {label})." + extra
    if status == 429 or name == "rate_limit_exceeded":
        return f"Comfy rate limit reached (HTTP 429 {label}).{wait}" + extra
    if status in (503, 504) or name == "service_unavailable":
        return f"Comfy is temporarily unavailable (HTTP {status} {label}).{wait}" + extra
    return f"Comfy {action} failed (HTTP {status} {label})." + extra


def format_comfy_error(response: requests.Response, api_key: str = "", action: str = "generation") -> str:
    name = ""
    messages: list[str] = []
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, dict):
        raw_name = payload.get("name") or ""
        name = str(raw_name).strip()
        errors = payload.get("errors")
        if isinstance(errors, list):
            messages = [str(item).strip() for item in errors if str(item).strip()]
        elif isinstance(errors, str) and errors.strip():
            messages = [errors.strip()]
        if not messages and payload.get("message"):
            messages = [str(payload["message"]).strip()]
    if messages:
        detail = "; ".join(messages)
    else:
        detail = (response.text or "").strip()
    detail = _redact(detail, api_key)[:500]
    retry_after = (response.headers.get("Retry-After") or "").strip()
    return describe_comfy_http_error(response.status_code, name, detail, retry_after, action=action)


def generate_stable_fast_3d(
    image_path: str | os.PathLike,
    api_key: str,
    *,
    texture_resolution: str | int = "1024",
    foreground_ratio: str | float = "0.85",
    remesh: str = "none",
    vertex_count: str | int | None = None,
    timeout: int = 180,
) -> bytes:
    """POST an image to Stable Fast 3D and return the GLB bytes."""
    key = (api_key or "").strip()
    if not key:
        raise ValueError(MISSING_KEY_MESSAGE)

    data = {
        "texture_resolution": str(texture_resolution),
        "foreground_ratio": str(foreground_ratio),
        "remesh": str(remesh),
    }
    if vertex_count is not None:
        data["vertex_count"] = str(vertex_count)

    path = Path(image_path)
    content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    try:
        with path.open("rb") as image_file:
            response = requests.post(
                STABLE_FAST_3D_URL,
                headers={
                    "Authorization": f"Bearer {key}",
                    "Accept": "model/gltf-binary",
                },
                files={"image": (path.name, image_file, content_type)},
                data=data,
                timeout=timeout,
            )
    except requests.Timeout:
        raise RuntimeError("Comfy Stable Fast 3D request timed out.") from None
    except requests.RequestException as exc:
        raise RuntimeError(
            f"Comfy Stable Fast 3D request failed ({exc.__class__.__name__})."
        ) from None

    if not response.ok:
        raise RuntimeError(format_comfy_error(response, key, action="3D generation"))

    body = response.content or b""
    if len(body) < 12 or body[:4] != b"glTF":
        raise RuntimeError(
            "Comfy returned a successful response that is not a GLB model. "
            "Stable Fast 3D on the compatibility API should return binary glTF."
        )
    return body


def generate_image_core(prompt: str, api_key: str, timeout: int = 120) -> bytes:
    """POST a prompt to Stable Image Core and return PNG bytes."""
    key = (api_key or "").strip()
    if not key:
        raise ValueError(MISSING_KEY_MESSAGE)
    prompt = (prompt or "").strip()
    if not prompt:
        raise ValueError("Enter an image prompt first.")

    try:
        response = requests.post(
            STABLE_IMAGE_CORE_URL,
            headers={
                "Authorization": f"Bearer {key}",
                "Accept": "image/*",
            },
            files={"none": ""},
            data={"prompt": prompt, "output_format": "png"},
            timeout=timeout,
        )
    except requests.Timeout:
        raise RuntimeError("Comfy image request timed out.") from None
    except requests.RequestException as exc:
        raise RuntimeError(
            f"Comfy image request failed ({exc.__class__.__name__})."
        ) from None

    if not response.ok:
        raise RuntimeError(format_comfy_error(response, key, action="image generation"))

    body = response.content or b""
    content_type = (response.headers.get("content-type") or "").lower()
    if not body or ("image/" not in content_type and not body.startswith(b"\x89PNG") and body[:2] != b"\xff\xd8"):
        raise RuntimeError("Comfy returned a successful response that is not image data.")
    return body


def _redact(text: str, api_key: str) -> str:
    if api_key:
        text = text.replace(api_key, "[redacted]")
    text = re.sub(r"(?i)bearer\s+\S+", "Bearer [redacted]", text)
    text = re.sub(
        r"(?i)(api[_-]?key|authorization)\s*[:=]\s*\S+",
        r"\1=[redacted]",
        text,
    )
    return text
