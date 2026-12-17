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
Reply with ONLY a JSON list of steps, no other text:
[{"action": "<name>", "arg": "<optional>"}, ...]
For multi-step commands return multiple steps in order, and end with a speak step confirming in Roman Urdu what was done, with {"action":"wait","arg":"2"} between slow steps.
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
- open_file : arg = path relative to project, e.g. lib/features/admin/presentation/admin_dashboard.dart (opens in Android Studio)
- open_folder : arg = folder relative to project, e.g. lib/features
- wait : arg = seconds
- press_tab / press_down / press_up
- hotkey : arg like ctrl+s or ctrl+shift+f
- open_app : arg = app name, e.g. chrome, notepad, calculator, explorer
- open_url : arg = full URL
- search_google : arg = search query
- click_at : arg = "x,y" as fractions 0-1 of screen, e.g. "0.5,0.8"
- speak : arg = short sentence to say aloud to the user (use to confirm what you did)
- look_at_screen : take a screenshot, SEE it, then decide next steps (use when you must find a button visually)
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
    start = min([i for i in (text.find("["), text.find("{")) if i >= 0])
    end = max(text.rfind("]"), text.rfind("}")) + 1
    plan = json.loads(text[start:end])
    return plan if isinstance(plan, list) else [plan]

def ask_model_with_screenshot(command: str) -> list:
    import base64, io
    import pyautogui
    img = pyautogui.screenshot()
    img.thumbnail((1280, 720))
    buf = io.BytesIO(); img.save(buf, format="JPEG", quality=70)
    b64 = base64.b64encode(buf.getvalue()).decode()
    r = requests.post("https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
        json={"model": MODEL, "temperature": 0,
              "messages": [{"role": "system", "content": SYSTEM},
                           {"role": "user", "content": [
                               {"type": "text", "text": f"Command: {command}\nThis is the current screen. Give next steps. Use click_at with x,y fractions to click buttons you see."},
                               {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]}]},
        timeout=90)
    r.raise_for_status()
    text = r.json()["choices"][0]["message"]["content"].strip()
    start = min([i for i in (text.find("["), text.find("{")) if i >= 0])
    end = max(text.rfind("]"), text.rfind("}")) + 1
    plan = json.loads(text[start:end])
    return plan if isinstance(plan, list) else [plan]

GUI_ACTIONS = {"run_app", "switch_window", "scroll_down", "scroll_up",
               "press_enter", "press_escape", "type_text", "press_tab",
               "press_down", "press_up", "hotkey", "click_at"}

def execute(action: str, arg: str = ""):
    # pyautogui sirf un actions ke liye chahiye jin mein mouse/keyboard hai;
    # baqi (Android Studio, website, bolna) is ke baghair bhi chalte hain.
    pyautogui = None
    if action in GUI_ACTIONS:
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
    elif action == "open_file" and arg:
        subprocess.Popen([ANDROID_STUDIO, os.path.join(PROJECT_DIR, arg)])
    elif action == "open_folder" and arg:
        os.startfile(os.path.join(PROJECT_DIR, arg))
    elif action == "wait":
        time.sleep(float(arg or 2))
    elif action == "press_tab":
        pyautogui.press("tab")
    elif action == "press_down":
        pyautogui.press("down")
    elif action == "press_up":
        pyautogui.press("up")
    elif action == "hotkey" and arg:
        pyautogui.hotkey(*arg.split("+"))
    elif action == "open_app" and arg:
        subprocess.Popen(f"start {arg}", shell=True)
    elif action == "open_url" and arg:
        webbrowser.open(arg)
    elif action == "search_google" and arg:
        webbrowser.open("https://www.google.com/search?q=" + requests.utils.quote(arg))
    elif action == "speak" and arg:
        subprocess.Popen(["powershell", "-Command",
            f"Add-Type -AssemblyName System.Speech; "
            f"(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{arg.replace(chr(39),'')}')"])
    elif action == "click_at" and arg:
        fx, fy = [float(v) for v in arg.split(",")]
        w, h = pyautogui.size()
        pyautogui.click(int(fx * w), int(fy * h))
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
            steps = ask_model(command)
            for _round in range(4):
                need_look = False
                for step in steps:
                    if step.get("action") == "look_at_screen":
                        need_look = True
                    else:
                        execute(step.get("action", "none"), step.get("arg", ""))
                    time.sleep(0.4)
                if not need_look:
                    break
                steps = ask_model_with_screenshot(command)
        except Exception as e:
            print("Error:", e)
        time.sleep(0.5)

if __name__ == "__main__":
    main()
