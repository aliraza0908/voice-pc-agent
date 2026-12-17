"""OpenRouter key + DeepSeek V4.1 Flash free endpoint ka chhota test.
START.bat agent se pehle chalata hai taake evaluation mein surprise na ho.
"""
import os
import sys

import requests

MODEL = "deepseek/deepseek-v4.1-flash-1214:free"


def main() -> int:
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        print("TEST FAIL: API key nahi mili.")
        return 1
    print("Key aur model test ho raha hai...")
    try:
        r = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}",
                     "Content-Type": "application/json"},
            json={"model": MODEL, "temperature": 0, "max_tokens": 20,
                  "messages": [{"role": "user",
                                "content": "Reply with exactly: OK"}]},
            timeout=60,
        )
    except Exception as e:
        print(f"TEST FAIL: internet/OpenRouter tak nahi pohanch saka ({e})")
        return 1
    if r.status_code == 401:
        print("TEST FAIL: API key ghalat hai (401). Key dobara copy karke paste karen.")
        return 1
    if r.status_code == 429:
        print("TEST FAIL: free limit abhi full hai (429). Thodi der baad dobara try karen.")
        return 1
    if r.status_code != 200:
        print(f"TEST FAIL: OpenRouter ne {r.status_code} diya: {r.text[:200]}")
        return 1
    try:
        reply = r.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        print(f"TEST FAIL: jawab samajh nahi aaya: {r.text[:200]}")
        return 1
    print(f"TEST PASS: key chal rahi hai, DeepSeek V4.1 Flash ne jawab diya: {reply[:40]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
