# Micro X Voice PC Agent

Control your PC by voice. The brain is **DeepSeek V4.1 Flash 1214**, served
through OpenRouter's **free endpoint**
(`deepseek/deepseek-v4.1-flash-1214:free`). The model runs on hosted GPUs;
only this small script runs on your PC. The model can only return allowlisted
actions — arbitrary code never runs.

**Live demo:** https://microx-voice-agent-ali.streamlit.app

## Setup (once, 5 minutes)
1. Sign in with Google at https://openrouter.ai (free, no card required)
2. Settings → Keys → create an API key
3. Clone this repo and double-click **START.bat**.
   Paste your API key the first time (it is saved in `.openrouter_key.txt`,
   which is gitignored and never reaches GitHub). START.bat finds Python,
   your project and Android Studio, installs packages, tests the key and
   model, then launches the agent.
4. Speak or type: "Open Android Studio", "Open the project", "Run the app",
   "Show the code", "Back to the presentation", "Open the live app"

## Safety
The model only proposes steps. Before anything runs, every step is checked
in code against an allowlist: known actions only, a fixed set of apps
(launched without a shell), http/https URLs only, and file paths that stay
inside the project. Anything else is blocked and printed, never executed.
Run the checks yourself with `python -m unittest test_agent_safety -v`.

To rehearse a command without touching the PC, set `AGENT_DRY_RUN=1`
before launching: every validated step is printed instead of executed,
and blocked steps are still reported. Turn it off for the real run.

## Notes
- The free endpoint is rate-limited (limited requests per day) — enough for
  demos and presentations, not production.
- Speech recognition uses Google's free service (internet required).
- If Android Studio is installed elsewhere, set `ANDROID_STUDIO_EXE`.

Micro X — AI integrations, chatbots, automations. WhatsApp: +92 307 1914273
