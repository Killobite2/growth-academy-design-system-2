"""
Optional, opt-in AI background/scene image generation for the photo field.
Generates ONLY a raw image from a prompt — never touches layout, copy, or the
brand pipeline. The resulting bytes are saved like any other photo and flow
through the exact same templates/*.py rendering path from that point on.

Provider is swappable behind generate_image()'s single function boundary.
Default: Pollinations.ai — free, keyless, single GET request.
"""

import urllib.error
import urllib.parse
import urllib.request

PROVIDER_URL = "https://image.pollinations.ai/prompt/{prompt}"
DEFAULT_WIDTH = 1080
DEFAULT_HEIGHT = 1350
TIMEOUT_SECONDS = 90  # real model inference on a novel prompt can take 30-60s+

STYLE_PRESETS = {
    "": "",
    "photo": "photographic, natural lighting",
    "illustration": "flat illustration style",
    "cinematic": "cinematic lighting, dramatic",
}


class AIImageError(Exception):
    """Message is safe to show directly in the form's error slot."""


def generate_image(prompt, width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT):
    if not prompt or not prompt.strip():
        raise AIImageError("Enter a prompt first.")

    encoded = urllib.parse.quote(prompt.strip())
    url = f"{PROVIDER_URL.format(prompt=encoded)}?width={width}&height={height}&nologo=true"
    # Pollinations sits behind Cloudflare, which 403s Python's default
    # "Python-urllib/x.y" User-Agent — send a browser-like one instead.
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})

    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as resp:
            data = resp.read()
    except urllib.error.HTTPError as e:
        raise AIImageError(f"AI image request failed (status {e.code}).")
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise AIImageError("AI image generation timed out — try again.")
        raise AIImageError("Couldn't reach the AI image service — check your network connection.")
    except TimeoutError:
        raise AIImageError("AI image generation timed out — try again.")

    if not data:
        raise AIImageError("AI image service returned an empty response.")

    return data
