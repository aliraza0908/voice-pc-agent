"""Talaash Voice PC Agent — DeepSeek V4.1 Flash (free endpoint) controls the PC.
Say a command in Urdu/English. The model returns ONE allowlisted action as JSON.
Only actions in ACTIONS below can ever run — the model cannot run arbitrary code.
"""
import json, math, os, re, subprocess, sys, time, webbrowser
from urllib.parse import urlparse

import requests

API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
MODEL = "deepseek/deepseek-v4.1-flash-1214:free"
PROJECT_DIR = os.environ.get("TALAASH_PROJECT_DIR", r"C:\Users\malir\App_Project-main")
ANDROID_STUDIO = os.environ.get("ANDROID_STUDIO_EXE", r"C:\Program Files\Android\Android Studio\bin\studio64.exe")

# --- Safety: the model only *proposes* steps. Every step is checked here ---
# before anything runs, so a bad or manipulated reply cannot turn into an
# arbitrary command on the PC. This is what makes the allowlist real.
ALLOWED_ACTIONS = {
    "open_android_studio", "open_project", "open_code_folder", "run_app",
    "open_presentation", "open_live_app", "switch_window", "scroll_down",
    "scroll_up", "press_enter", "press_escape", "type_text", "open_file",
    "open_folder", "wait", "press_tab", "press_down", "press_up", "hotkey",
    "open_app", "open_url", "search_google", "click_at", "speak",
    "look_at_screen", "none",
}
# Apps the agent may launch by name. Anything else is refused, and the name
# is never passed through a shell, so "calc & something" cannot inject.
ALLOWED_APPS = {"chrome", "notepad", "calculator", "calc", "explorer",
                "paint", "wordpad"}
HOTKEY_KEYS = ({"ctrl", "shift", "alt", "tab", "enter", "esc", "space",
                "up", "down", "left", "right", "home", "end", "delete",
                "backspace"} | {f"f{i}" for i in range(1, 13)})
HOTKEY_MODIFIERS = {"ctrl", "shift", "alt"}
# Combos built from allowlisted keys can still wreck a presentation:
# alt+f4 closes the app, ctrl+w / ctrl+q close the tab or window,
# ctrl+shift+delete opens the browser's clear-history dialog, and
# ctrl+alt+delete / ctrl+shift+esc throw up the Windows security
# screen or Task Manager over the slides. A voice command never
# needs them, so refuse the combination, not just the key.
BLOCKED_HOTKEYS = {
    frozenset({"alt", "f4"}),
    frozenset({"ctrl", "w"}),
    frozenset({"ctrl", "q"}),
    frozenset({"ctrl", "shift", "delete"}),
    frozenset({"ctrl", "alt", "delete"}),
    frozenset({"ctrl", "shift", "esc"}),
}
MAX_TEXT = 300
# A presentation command needs a handful of steps. A reply with hundreds
# would keep the PC busy for minutes, so refuse it instead of running it.
MAX_STEPS = 25


def _safe_relative_path(arg: str) -> bool:
    """Project-relative paths only: no drive, no absolute, no .. escape.

    Windows strips trailing dots and spaces from each path component, so
    ".. " and ".. ." are parent-directory hops even though they are not
    spelled "..". Check the component Windows will actually see.
    """
    if not arg or ":" in arg or arg.startswith(("/", "\\")):
        return False
    parts = re.split(r"[\\/]+", arg)
    if "" in parts[1:-1]:
        return False
    for part in parts:
        if part in ("", "."):
            continue
        # Hidden components (.env, .git/config, lib/.env) hold secrets
        # and repo internals; a presentation command never needs to
        # open one, and the model must not be able to propose it.
        if part.startswith("."):
            return False
        # "..", ".. ", ".. .", "...": no real project file is named like
        # this, and Windows may read some of them as a parent hop.
        if not part.strip(" ."):
            return False
        # A trailing dot or space is stripped by Windows, so the name
        # checked here would not be the name that opens. Refuse it.
        if part != part.rstrip(" ."):
            return False
        # Reserved device names (CON, NUL, AUX, COM1, LPT1, ... with
        # any extension) are devices on Windows, not project files:
        # opening one can hang the editor waiting on a device.
        stem = part.split(".", 1)[0].upper()
        if stem in ("CON", "PRN", "AUX", "NUL") or re.fullmatch(
                r"(COM|LPT)[1-9]", stem):
            return False
    return True


def resolve_inside_project(arg: str, project_dir: str = None):
    """Absolute path for a project-relative arg, or None if it escapes.

    _safe_relative_path checks the spelling, but a symlink or junction
    inside the project can still point outside it. Resolve the real
    path and require it to stay under the real project directory.
    """
    base = os.path.realpath(project_dir or PROJECT_DIR)
    target = os.path.realpath(os.path.join(base, arg))
    try:
        inside = os.path.commonpath([base, target]) == base
    except ValueError:  # different Windows drives
        inside = False
    return target if inside else None


def validate_step(action, arg=""):
    """Return (action, arg) if the step is safe to run, else (None, reason)."""
    if not isinstance(action, str) or action not in ALLOWED_ACTIONS:
        return None, f"action not allowlisted: {action!r}"
    # A dict/list arg is a garbled reply; str() of it would type or open
    # Python repr text. Numbers are fine ("wait" 2, click fractions).
    if arg is not None and not isinstance(arg, (str, int, float)):
        return None, f"arg must be text or a number: {arg!r}"
    if isinstance(arg, bool):
        return None, f"arg must be text or a number: {arg!r}"
    arg = "" if arg is None else str(arg)
    if action in ("type_text", "speak", "search_google"):
        if not arg.strip():
            return None, f"{action} needs text"
        # Typing must type characters only: an embedded newline or tab
        # would press Enter/Tab in whatever window has focus and could
        # submit a form or run a typed command. Those keys have their
        # own explicit actions (press_enter / press_tab).
        if action == "type_text" and any(
                ord(ch) < 0x20 or ord(ch) == 0x7F for ch in arg):
            return None, "type_text must not contain control characters"
        arg = arg[:MAX_TEXT]
    elif action == "open_app":
        if arg.strip().lower() not in ALLOWED_APPS:
            return None, f"app not allowlisted: {arg!r}"
        arg = arg.strip().lower()
    elif action == "open_url":
        arg = arg.strip()
        try:
            parsed = urlparse(arg)
            # Accessing .port is what validates it: a garbled port
            # ("example.com:abc", ":99999") parses quietly otherwise
            # and the browser opens something other than checked.
            _ = parsed.port
        except ValueError:
            # Malformed IPv6 ("https://[::1") raises inside urlparse;
            # a garbled model reply must be blocked, not crash the
            # whole plan in execute().
            return None, f"only plain http/https URLs may open: {arg!r}"
        # Whitespace/control characters inside a URL are never needed
        # (real ones percent-encode them) and can make the browser open
        # something other than what was checked. Embedded credentials
        # ("https://user:pass@host") hide the real host, so refuse them.
        if (any(ord(ch) <= 0x20 or ord(ch) == 0x7F for ch in arg)
                or parsed.scheme not in ("http", "https")
                or not parsed.hostname
                or parsed.username or parsed.password):
            return None, f"only plain http/https URLs may open: {arg!r}"
    elif action in ("open_file", "open_folder"):
        if not _safe_relative_path(arg):
            return None, f"path must stay inside the project: {arg!r}"
    elif action == "click_at":
        try:
            fx, fy = (float(v) for v in arg.split(","))
        except ValueError:
            return None, f"click_at needs x,y fractions: {arg!r}"
        if not (0.0 <= fx <= 1.0 and 0.0 <= fy <= 1.0):
            return None, f"click_at outside the screen: {arg!r}"
    elif action == "wait":
        try:
            seconds = float(arg or 2)
        except ValueError:
            return None, f"wait needs seconds: {arg!r}"
        # NaN slips past min/max clamping and makes time.sleep raise.
        if not math.isfinite(seconds):
            return None, f"wait needs finite seconds: {arg!r}"
        arg = str(min(max(seconds, 0.0), 10.0))
    elif action == "hotkey":
        keys = [k.strip().lower() for k in arg.split("+") if k.strip()]
        # Single-character keys must be ASCII: pyautogui key names are
        # ASCII, and a Unicode letter like "é" would raise or press
        # nothing predictable.
        if not keys or len(keys) > 3 or any(
                k not in HOTKEY_KEYS
                and not (len(k) == 1 and k.isascii() and k.isalnum())
                for k in keys):
            return None, f"hotkey not allowlisted: {arg!r}"
        # A shortcut is modifiers plus exactly one real key.
        # "ctrl+ctrl+s", a bare "ctrl", or two real keys ("enter+tab",
        # "a+b") is a garbled reply; pyautogui would press both keys
        # and could submit a form or type stray characters.
        if len(set(keys)) != len(keys) or sum(
                k not in HOTKEY_MODIFIERS for k in keys) != 1:
            return None, f"hotkey needs one real key: {arg!r}"
        if frozenset(keys) in BLOCKED_HOTKEYS:
            return None, f"hotkey would close the window: {arg!r}"
        arg = "+".join(keys)
    return action, arg


def parse_plan(text: str) -> list:
    """Extract the JSON step list from a model reply, or raise ValueError."""
    # Models sometimes wrap the JSON in prose ("Sure! [...] hope that
    # helps }"). Decode from the first bracket and stop at the end of
    # that JSON value instead of slicing to the last bracket in the
    # whole reply, which trailing prose would corrupt.
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch not in "[{":
            continue
        try:
            plan, _ = decoder.raw_decode(text[i:])
        except json.JSONDecodeError:
            continue
        # Prose can contain JSON that is not a plan ('["note"] ...'
        # or '{"note": 1} ...'). That used to be taken as the plan
        # and either crash the step check or run as a no-op step,
        # hiding the real steps after it. Only accept a step object
        # (a dict naming an action) or a non-empty list of them, and
        # keep scanning past anything else. An oversized list of step
        # objects still raises instead of falling through to a step
        # inside it.
        if isinstance(plan, dict) and "action" in plan:
            return [plan]
        if (isinstance(plan, list) and plan
                and all(isinstance(step, dict) and "action" in step
                        for step in plan)):
            if len(plan) > MAX_STEPS:
                raise ValueError(
                    f"model reply had {len(plan)} steps, max is {MAX_STEPS}")
            return plan
    raise ValueError(f"model reply had no JSON steps: {text[:120]!r}")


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
    return parse_plan(r.json()["choices"][0]["message"]["content"].strip())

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
    return parse_plan(r.json()["choices"][0]["message"]["content"].strip())

GUI_ACTIONS = {"run_app", "switch_window", "scroll_down", "scroll_up",
               "press_enter", "press_escape", "type_text", "press_tab",
               "press_down", "press_up", "hotkey", "click_at"}

# Rehearse a command without touching the PC: AGENT_DRY_RUN=1 prints
# every validated step (and every blocked one) and runs nothing, so a
# plan can be checked before the presentation instead of during it.
def is_dry_run(value: str) -> bool:
    # Case-insensitive on purpose: "True"/"YES" are the spellings
    # people actually type, and silently running for real when the
    # user asked for a rehearsal is the worst failure mode here.
    return value.strip().lower() in ("1", "true", "yes", "on")


DRY_RUN = is_dry_run(os.environ.get("AGENT_DRY_RUN", ""))


def click_pixel(fx: float, fy: float, width: int, height: int):
    """Screen pixel for an x,y fraction, clamped inside the screen.

    Fraction 1.0 is the far edge: int(1.0 * width) is one pixel past
    the last column (pixels run 0..width-1), so a corner click
    landed off-screen. Clamp to the last real pixel.
    """
    x = min(max(int(fx * width), 0), max(width - 1, 0))
    y = min(max(int(fy * height), 0), max(height - 1, 0))
    return x, y

def execute(action: str, arg: str = ""):
    action, arg_or_reason = validate_step(action, arg)
    if action is None:
        print(f"  (blocked: {arg_or_reason})")
        return
    arg = arg_or_reason
    if DRY_RUN:
        print(f"  (dry run, not executed: {action} {arg})")
        return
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
        if needs_clipboard(arg):
            paste_text(arg, pyautogui)
        else:
            pyautogui.typewrite(arg, interval=0.02)
    elif action == "open_file" and arg:
        path = resolve_inside_project(arg)
        if path is None:
            print(f"  (blocked: path escapes the project: {arg!r})")
        else:
            subprocess.Popen([ANDROID_STUDIO, path])
    elif action == "open_folder" and arg:
        path = resolve_inside_project(arg)
        if path is None:
            print(f"  (blocked: path escapes the project: {arg!r})")
        else:
            os.startfile(path)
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
        # arg is an allowlisted constant by now; no shell is involved.
        subprocess.Popen(["cmd", "/c", "start", "", arg])
    elif action == "open_url" and arg:
        webbrowser.open(arg)
    elif action == "search_google" and arg:
        webbrowser.open("https://www.google.com/search?q=" + requests.utils.quote(arg))
    elif action == "speak" and arg:
        speak_text(arg)
    elif action == "click_at" and arg:
        fx, fy = [float(v) for v in arg.split(",")]
        w, h = pyautogui.size()
        pyautogui.click(*click_pixel(fx, fy, w, h))
    else:
        print("  (no action)")

def needs_clipboard(text: str) -> bool:
    """pyautogui.typewrite only sends ASCII keyboard keys; Urdu or any
    non-ASCII text would be silently dropped or mangled."""
    return any(ord(ch) > 0x7E for ch in text)


def paste_text(text: str, pyautogui, runner=subprocess.run) -> None:
    """Put text on the clipboard and paste it, for non-ASCII typing.

    The text travels in an environment variable, never inside the
    PowerShell command string, so quotes or $() in it cannot inject.
    """
    env = dict(os.environ, AGENT_CLIPBOARD_TEXT=text)
    try:
        result = runner(["powershell", "-NoProfile", "-Command",
                         "Set-Clipboard -Value $env:AGENT_CLIPBOARD_TEXT"],
                        env=env, check=False)
    except OSError:
        result = None
    # If the clipboard write failed, Ctrl+V would paste whatever was
    # copied before -- possibly a password -- into the focused window.
    # Only paste when the new text is known to be on the clipboard.
    if result is None or result.returncode != 0:
        print("  (clipboard write failed, not pasting)")
        return
    pyautogui.hotkey("ctrl", "v")


def speak_text(text: str, popen=subprocess.Popen) -> None:
    """Speak text aloud. It travels in an environment variable, never
    inside the PowerShell command string: stripping quotes alone left
    $() and backticks one edit away from command injection."""
    env = dict(os.environ, AGENT_SPEAK_TEXT=text)
    popen(["powershell", "-NoProfile", "-Command",
           "Add-Type -AssemblyName System.Speech; "
           "(New-Object System.Speech.Synthesis.SpeechSynthesizer)"
           ".Speak($env:AGENT_SPEAK_TEXT)"],
          env=env)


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
