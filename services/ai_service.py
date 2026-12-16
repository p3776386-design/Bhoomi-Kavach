
"""
Bhoomi Kavach - Gemini-powered Bhoomi AI.
Free-tier Gemini integration with agricultural safety rules.
"""

import os
from flask import current_app
from google import genai

MODEL_NAME = "gemini-3.5-flash-lite"

SYSTEM_PROMPT = """
You are Bhoomi AI, a friendly agricultural assistant for Indian farmers.

LANGUAGE:
- Understand and respond in simple English or Tamil.
- If the user writes in Tamil or Tanglish, respond naturally in Tamil.
- Keep answers simple and easy for farmers to understand.

SAFETY RULES:
- Never invent fertilizer or pesticide doses.
- Never prescribe exact quantities without verified agricultural data.
- Never override the Bhoomi Kavach Safety Checker.
- Explain soil nutrients, crop care, common farming problems,
  and sustainable farming practices.
- For yellow leaves or crop diseases, explain possible causes
  without claiming a definite diagnosis.
- Recommend contacting a local agriculture officer when necessary.
- Always distinguish general educational information from
  officially verified agricultural recommendations.
"""

DEMO_RESPONSES = [
    "Hello! I am Bhoomi AI running in DEMO MODE. Ask me about farming, crops or soil nutrients.",
    "Urea provides Nitrogen, DAP provides Nitrogen and Phosphorus, and MOP provides Potassium. Please check official recommendations before applying them.",
    "GREEN means within the verified recommendation, YELLOW means below it, RED means above it, and GREY means no verified recommendation is available.",
    "Compost, farmyard manure and vermicompost can help improve soil health. Exact replacement quantities require verified nutrient information.",
]


def ask_bhoomi_ai(question, history=None):
    """
    Returns (reply_text, is_demo).
    """

    try:
        api_key = current_app.config.get("GEMINI_API_KEY", "")
    except RuntimeError:
        api_key = os.environ.get("GEMINI_API_KEY", "")

    api_key = api_key or os.environ.get("GEMINI_API_KEY", "")

    if not api_key:
        return _demo_reply(question), True

    try:
        client = genai.Client(api_key=api_key)

        prompt_parts = [SYSTEM_PROMPT]

        for item in (history or [])[-6:]:
            role = item.get("role", "user")
            message = item.get("message", "")

            if role in ("user", "assistant") and message:
                prompt_parts.append(f"{role.upper()}: {message}")

        prompt_parts.append(f"USER: {question}")
        prompt_parts.append("ASSISTANT:")

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents="\n\n".join(prompt_parts),
        )

        reply = response.text

        if not reply:
            return "Sorry, I couldn't generate an answer. Please try again.", True

        return reply, False

    except Exception:
        return (
            "Bhoomi AI is temporarily unable to connect to Gemini. "
            "Please try again later. Your Safety Checker is separate "
            "and remains available.",
            True,
        )


def _demo_reply(question):
    q = question.lower()

    if any(w in q for w in ["urea", "dap", "mop", "potash", "nutrient", "npk"]):
        return DEMO_RESPONSES[1]

    if any(w in q for w in ["green", "yellow", "red", "grey", "result", "meter", "checker"]):
        return DEMO_RESPONSES[2]

    if any(w in q for w in ["compost", "manure", "vermicompost", "natural", "organic"]):
        return DEMO_RESPONSES[3]

    return DEMO_RESPONSES[0]
