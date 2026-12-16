"""
Bhoomi Kavach - Image / vision service.
Crop photos are always uploaded and previewed. AI vision suggestions are
only produced if a real vision API is configured AND responds. Every AI
suggestion is labelled AI SUGGESTION - UNCONFIRMED. We never produce doses
from photographs.
"""
import os

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def analyze_crop_image(filepath):
    """
    Return (suggestion_text, is_ai) . is_ai=False means no working vision
    API, so the caller must show 'image analysis unavailable'.
    """
    from flask import current_app
    api_key = None
    try:
        api_key = current_app.config.get("OPENAI_API_KEY", "")
    except RuntimeError:
        pass
    api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        return None, False
    try:
        import base64
        import requests
        with open(filepath, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": "gpt-4o-mini",
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": (
                            "Describe in 2-3 simple sentences what visible issue this crop "
                            "photo might show. This is an unconfirmed educational suggestion "
                            "only. NEVER give fertilizer or pesticide doses.")},
                        {"type": "image_url",
                         "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}
                    ]
                }],
                "max_tokens": 200
            },
            timeout=45,
        )
        if resp.status_code != 200:
            return None, False
        text = resp.json()["choices"][0]["message"]["content"]
        return text, True
    except Exception:
        return None, False
