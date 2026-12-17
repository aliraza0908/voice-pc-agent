"""Talaash Voice PC Agent — DeepSeek V4.1 Flash (free endpoint) controls the PC.
Say a command in Urdu/English. The model returns ONE allowlisted action as JSON.
Only actions in ACTIONS below can ever run — the model cannot run arbitrary code.
"""
import json, os, subprocess, sys, time, webbrowser
import requests

API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
MODEL = "deepseek/deepseek-v4.1-flash-1214:free"
PROJECT_DIR = os.environ.get("TALAASH_PROJECT_DIR", r"C:\Users\malir\App_Project-main")
ANDROID_STUDIO = os.environ.get("ANDROID_STUDIO_EXE", r"C:\Program Files\Android\Android Studio\bin\studio64.exe")

SYSTEM = """You control a Windows PC during a university presentation.
Reply with ONLY one JSON object, no other text:
{"action": "<name>", "arg": "<optional>"}
Allowed actions:
- open_android_studio : open Android Studio
- open_project : open the Talaash project in Android Studio
- open_code_folder : open lib/features folder in Explorer
- run_app : press Shift+F10 in Android Studio (run app)
- open_presentation : open the HTML presentation in Chrome
- open_live_app : open the live Talaash web app
- switch_window : Alt+Tab to previous window
- scroll_down / scroll_up
- press_enter / press_escape
- type_text : arg = text to type
- none : command not understood
The user may speak Urdu (Roman) or English. Map intent to the closest action."""

def ask_model(command: str) -> dict:
    r = requests.post("https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
        json={"model": MODEL, "temperature": 0,
              "messages": [{"role": "system", "content": SYSTEM},
                           {"role": "user", "content": command}]},
        timeout=60)
    r.raise_for_status()
    text = r.json()["choices"][0]["message"]["content"].strip()
    text = text[text.find("{"):text.rfind("}")+1]
    return json.loads(text)

def execute(action: str, arg: str = ""):
    import pyautogui
    print(f"  -> {action} {arg}")
    if action == "open_android_studio":
        subprocess.Popen([ANDROID_STUDIO])
    elif action == "open_project":
        subprocess.Popen([ANDROID_STUDIO, PROJECT_DIR])
    elif action == "open_code_folder":
        os.startfile(os.path.join(PROJECT_DIR, "lib", "features"))
    elif action == "run_app":
        pyautogui.hotkey("shift", "f10")
    elif action == "open_presentation":
        webbrowser.open("file:///" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "Talaash-Presentation.html"))
    elif action == "open_live_app":
        webbrowser.open("https://talaash-app-amber.vercel.app")
    elif action == "switch_window":
        pyautogui.hotkey("alt", "tab")
    elif action == "scroll_down":
        pyautogui.scroll(-600)
    elif action == "scroll_up":
        pyautogui.scroll(600)
    elif action == "press_enter":
        pyautogui.press("enter")
    elif action == "press_escape":
        pyautogui.press("esc")
    elif action == "type_text" and arg:
        pyautogui.typewrite(arg, interval=0.02)
    else:
        print("  (no action)")

def listen() -> str:
    import speech_recognition as sr
    r = sr.Recognizer()
    with sr.Microphone() as src:
        print("Sun raha hun... bolen (ya type karen, khaali Enter = mic):")
        audio = r.listen(src, timeout=10, phrase_time_limit=8)
    return r.recognize_google(audio, language="ur-PK")

def main():
    if not API_KEY:
        sys.exit("Pehle OPENROUTER_API_KEY set karen. README dekhen.")
    print("=== Talaash Voice PC Agent (DeepSeek V4.1 Flash) ===")
    while True:
        try:
            typed = input("\nCommand type karen ya mic ke liye Enter: ").strip()
            command = typed or listen()
        except KeyboardInterrupt:
            break
        except Exception as e:
            print("Mic error:", e); continue
        if command.lower() in ("exit", "quit", "band karo"):
            break
        print("Command:", command)
        try:
            plan = ask_model(command)
            execute(plan.get("action", "none"), plan.get("arg", ""))
        except Exception as e:
            print("Error:", e)
        time.sleep(0.5)

if __name__ == "__main__":
    main()
