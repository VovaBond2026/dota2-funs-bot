"""Print Gemini models available to this API key (checks the key works)."""

import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from twitch import load_dotenv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, ".env"))
key = os.environ.get("GEMINI_API_KEY")
req = urllib.request.Request(
    "https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
    headers={"x-goog-api-key": key},
)
with urllib.request.urlopen(req, timeout=30) as r:
    models = json.load(r)["models"]
for m in models:
    if "generateContent" in m.get("supportedGenerationMethods", []):
        print(m["name"], "-", m.get("displayName", ""))
