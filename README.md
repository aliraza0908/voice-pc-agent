# Talaash Voice PC Agent

Voice se PC control — brain **DeepSeek V4.1 Flash 1214** hai, jo OpenRouter par
**free endpoint** (`deepseek/deepseek-v4.1-flash-1214:free`) se chalta hai.
Model kisi aur ke GPU server par deployed hai; hamare PC par sirf ye chhoti
script chalti hai. Model sirf allowlisted actions de sakta hai — arbitrary
code kabhi run nahi hota.

## Setup (ek dafa, 5 minute)
1. https://openrouter.ai par Google se sign in karen (free, card nahi chahiye)
2. Settings → Keys → API key banayen
3. Laptop par repo download/clone karke bas **START.bat double-click** karen.
   Pehli dafa API key paste karni hai (phir `.openrouter_key.txt` mein save
   rehti hai, jo `.gitignore` mein hai — GitHub par kabhi nahi jayegi).
   START.bat khud Python, Talaash project aur Android Studio dhoondta hai,
   packages install karta hai, key+model test karke phir agent chalata hai.
   (Manual tareeqa sirf CMD mein: `set OPENROUTER_API_KEY=...` phir
   `python agent.py` — PowerShell mein `set` nahi chalta, wahan
   `$env:OPENROUTER_API_KEY="..."` likhna parta hai.)
4. Bolen ya type karen: "Android Studio open karo", "project open karo",
   "app run karo", "code dikhao", "presentation par wapas", "live app kholo"

## Notes
- Free endpoint rate-limited hai (roz ke limited requests) — presentation
  ke liye kaafi hai, production ke liye nahi.
- Speech recognition Google ki free service use karti hai (internet chahiye).
- Android Studio ka path alag ho to `ANDROID_STUDIO_EXE` set karen.
