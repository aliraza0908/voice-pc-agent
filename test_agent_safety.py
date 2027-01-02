"""Safety tests for the Voice PC Agent step validator.

Run: python -m unittest test_agent_safety -v
These never touch the mouse, keyboard or network: they only check that
validate_step / parse_plan accept the commands the agent is meant to run
and refuse everything else a model reply could try to smuggle in.
"""
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import agent
from agent import parse_plan, validate_step


class LegitCommandsPass(unittest.TestCase):
    def test_presentation_commands(self):
        for action, arg in [
            ("open_android_studio", ""),
            ("open_project", ""),
            ("run_app", ""),
            ("open_live_app", ""),
            ("switch_window", ""),
            ("scroll_down", ""),
            ("speak", "Android Studio khul gaya hai"),
            ("type_text", "hello"),
            ("search_google", "flutter mvvm"),
            ("open_app", "chrome"),
            ("open_app", "Notepad"),
            ("open_url", "https://talaash-app-amber.vercel.app"),
            ("open_file", "lib/features/admin/presentation/admin_dashboard.dart"),
            ("open_folder", "lib/features"),
            ("click_at", "0.5,0.8"),
            ("wait", "2"),
            ("hotkey", "ctrl+s"),
            ("hotkey", "ctrl+shift+f"),
            ("look_at_screen", ""),
        ]:
            with self.subTest(action=action, arg=arg):
                ok, _ = validate_step(action, arg)
                self.assertEqual(ok, action)


class DangerousStepsBlocked(unittest.TestCase):
    def test_unknown_action(self):
        self.assertIsNone(validate_step("run_shell", "calc")[0])
        self.assertIsNone(validate_step("delete_file", "x")[0])
        self.assertIsNone(validate_step(None, "")[0])

    def test_open_app_injection(self):
        self.assertIsNone(validate_step("open_app", "calc & del C:\\")[0])
        self.assertIsNone(validate_step("open_app", "powershell")[0])
        self.assertIsNone(validate_step("open_app", "cmd")[0])

    def test_open_url_schemes(self):
        self.assertIsNone(validate_step("open_url", "file:///C:/Windows")[0])
        self.assertIsNone(validate_step("open_url", "javascript:alert(1)")[0])
        self.assertIsNone(validate_step("open_url", "not a url")[0])

    def test_path_escape(self):
        self.assertIsNone(validate_step("open_file", "../../secret.txt")[0])
        self.assertIsNone(validate_step("open_file", r"C:\Windows\win.ini")[0])
        self.assertIsNone(validate_step("open_folder", "/etc")[0])
        self.assertIsNone(validate_step("open_file", "")[0])

    def test_path_escape_windows_spellings(self):
        # Windows strips trailing dots/spaces per component, so these
        # spellings must not pass as harmless folder names.
        for path in [r"lib/.. /.. /secret.txt", ".. ", ".. .", "lib/.../x",
                     "lib/features /admin", "lib/features./admin"]:
            with self.subTest(path=path):
                self.assertIsNone(validate_step("open_file", path)[0])
        # Ordinary names with dots inside still pass.
        ok, _ = validate_step("open_file", "lib/my file.test.dart")
        self.assertEqual(ok, "open_file")

    def test_windows_reserved_device_names_blocked(self):
        # CON/NUL/AUX/COM1 are devices on Windows even with an
        # extension; opening one can hang the editor mid-demo.
        for path in ["NUL", "lib/con.txt", "aux", "lib/com1.dart",
                     "lpt9"]:
            with self.subTest(path=path):
                self.assertIsNone(validate_step("open_file", path)[0])
        # Names merely starting with a reserved word still pass.
        for path in ["lib/console.dart", "lib/contract.dart"]:
            with self.subTest(path=path):
                self.assertEqual(validate_step("open_file", path)[0],
                                 "open_file")

    def test_hidden_paths_blocked(self):
        # .env and .git hold secrets/repo internals; opening them on
        # screen mid-presentation is never a legitimate command.
        for path in [".env", ".git/config", "lib/.env", ".gitignore"]:
            with self.subTest(path=path):
                self.assertIsNone(validate_step("open_file", path)[0])
        self.assertIsNone(validate_step("open_folder", ".git")[0])
        ok, _ = validate_step("open_file", "lib/main.dart")
        self.assertEqual(ok, "open_file")

    def test_click_and_wait_bounds(self):
        self.assertIsNone(validate_step("click_at", "2,0.5")[0])
        self.assertIsNone(validate_step("click_at", "left,top")[0])
        ok, arg = validate_step("wait", "9999")
        self.assertEqual((ok, arg), ("wait", "10.0"))
        self.assertIsNone(validate_step("wait", "nan")[0])
        self.assertIsNone(validate_step("wait", "inf")[0])

    def test_hotkey_allowlist(self):
        self.assertIsNone(validate_step("hotkey", "win+r")[0])
        self.assertIsNone(validate_step("hotkey", "ctrl+alt+delete+shift")[0])

    def test_hotkey_window_closing_combos_blocked(self):
        # Every key here is allowlisted on its own; the combination is
        # what closes the app/tab mid-presentation.
        for combo in ["alt+f4", "f4+alt", "ctrl+w", "ctrl+q",
                      "ctrl+shift+delete", "ctrl+alt+delete",
                      "delete+alt+ctrl", "ctrl+shift+esc"]:
            with self.subTest(combo=combo):
                self.assertIsNone(validate_step("hotkey", combo)[0])
        # Ordinary shortcuts still pass.
        for combo in ["ctrl+s", "ctrl+shift+f", "alt+tab", "shift+f10"]:
            with self.subTest(combo=combo):
                self.assertEqual(validate_step("hotkey", combo)[0], "hotkey")

    def test_hotkey_garbled_combos_blocked(self):
        for combo in ["ctrl", "ctrl+shift", "ctrl+ctrl+s", "s+s"]:
            with self.subTest(combo=combo):
                self.assertIsNone(validate_step("hotkey", combo)[0])

    def test_hotkey_two_real_keys_blocked(self):
        # pyautogui would press both keys: enter+tab can submit a
        # form, a+b types stray characters. A shortcut is modifiers
        # plus exactly one real key, and that key must be ASCII.
        for combo in ["enter+tab", "a+b", "f5+f6", "ctrl+é"]:
            with self.subTest(combo=combo):
                self.assertIsNone(validate_step("hotkey", combo)[0])
        for combo in ["ctrl+s", "alt+tab", "shift+f10", "f5"]:
            with self.subTest(combo=combo):
                self.assertEqual(validate_step("hotkey", combo)[0], "hotkey")

    def test_empty_text(self):
        self.assertIsNone(validate_step("type_text", "  ")[0])
        self.assertIsNone(validate_step("speak", "")[0])

    def test_type_text_control_characters(self):
        # A newline/tab inside typed text would press Enter/Tab in the
        # focused window; those keys have their own explicit actions.
        for text in ["hello\nworld", "a\tb", "done\r", "bell\x07"]:
            with self.subTest(text=text):
                self.assertIsNone(validate_step("type_text", text)[0])
        ok, _ = validate_step("type_text", "Assalamualaikum, Talaash!")
        self.assertEqual(ok, "type_text")

    def test_open_url_smuggling(self):
        for url in ["https://exa mple.com",
                    "https://example.com/\nfile:///C:/Windows",
                    "https://user:pass@example.com",
                    "https://trusted.example@evil.example/"]:
            with self.subTest(url=url):
                self.assertIsNone(validate_step("open_url", url)[0])
        # Percent-encoded spaces and a normal query still pass.
        ok, _ = validate_step(
            "open_url", "https://example.com/search?q=flutter%20mvvm")
        self.assertEqual(ok, "open_url")

    def test_open_url_malformed_is_blocked_not_a_crash(self):
        # urlparse raises on a malformed IPv6 host, and a garbled
        # port only raises when .port is read. Either used to escape
        # validate_step (crash) or slip through to the browser.
        for url in ["https://[::1", "https://example.com:abc/x",
                    "https://example.com:99999/x"]:
            with self.subTest(url=url):
                self.assertIsNone(validate_step("open_url", url)[0])
        ok, _ = validate_step("open_url", "https://example.com:8443/x")
        self.assertEqual(ok, "open_url")


class ParsePlan(unittest.TestCase):
    def test_list_and_single_object(self):
        self.assertEqual(
            parse_plan('[{"action": "open_project"}]'),
            [{"action": "open_project"}],
        )
        self.assertEqual(
            parse_plan('Sure! {"action": "run_app"}'),
            [{"action": "run_app"}],
        )

    def test_no_json_raises_clear_error(self):
        with self.assertRaises(ValueError):
            parse_plan("I cannot do that.")

    def test_non_object_steps_raise_clear_error(self):
        for reply in ['["open_project"]', "[123]", "[]"]:
            with self.subTest(reply=reply):
                with self.assertRaises(ValueError):
                    parse_plan(reply)

    def test_prose_around_json_still_parses(self):
        # Trailing prose with a stray brace used to corrupt the slice.
        self.assertEqual(
            parse_plan('Sure! [{"action": "run_app"}] hope that helps }'),
            [{"action": "run_app"}],
        )
        self.assertEqual(
            parse_plan('Steps: {"action": "wait", "arg": "2"} done ]'),
            [{"action": "wait", "arg": "2"}],
        )

    def test_non_plan_json_in_prose_is_skipped(self):
        # JSON in the prose before the steps is not the plan; it used
        # to raise (or run as a no-op) and hide the real steps.
        self.assertEqual(
            parse_plan('["note"] [{"action": "run_app"}]'),
            [{"action": "run_app"}],
        )
        self.assertEqual(
            parse_plan('{"note": 1} [{"action": "run_app"}]'),
            [{"action": "run_app"}],
        )

    def test_non_scalar_arg_blocked(self):
        # str() of a dict/list would type Python repr into the window.
        self.assertIsNone(validate_step("type_text", {"text": "hi"})[0])
        self.assertIsNone(validate_step("open_url", ["https://x.example"])[0])
        self.assertIsNone(validate_step("wait", True)[0])
        # Plain numbers are legitimate args.
        self.assertEqual(validate_step("wait", 2), ("wait", "2.0"))

    def test_oversized_plan_raises_clear_error(self):
        reply = "[" + ",".join(
            ['{"action": "wait", "arg": "10"}'] * 26) + "]"
        with self.assertRaises(ValueError):
            parse_plan(reply)


class ResolveInsideProject(unittest.TestCase):
    def test_normal_path_resolves_inside(self):
        with tempfile.TemporaryDirectory() as base:
            os.makedirs(os.path.join(base, "lib"))
            resolved = agent.resolve_inside_project("lib/main.dart", base)
            self.assertEqual(
                resolved,
                os.path.join(os.path.realpath(base), "lib", "main.dart"))

    def test_symlink_escape_is_refused(self):
        # The spelling is project-relative, but the link points out.
        with tempfile.TemporaryDirectory() as base, \
                tempfile.TemporaryDirectory() as outside:
            try:
                os.symlink(outside, os.path.join(base, "linked"))
            except (OSError, NotImplementedError):
                self.skipTest("symlinks not available here")
            self.assertIsNone(
                agent.resolve_inside_project("linked/secret.txt", base))


class ClickPixel(unittest.TestCase):
    def test_corner_fraction_stays_on_screen(self):
        # 1.0 * width is one pixel past the last column.
        self.assertEqual(agent.click_pixel(1.0, 1.0, 1920, 1080),
                         (1919, 1079))
        self.assertEqual(agent.click_pixel(0.0, 0.0, 1920, 1080), (0, 0))
        self.assertEqual(agent.click_pixel(0.5, 0.5, 1920, 1080),
                         (960, 540))


class ClipboardTyping(unittest.TestCase):
    def test_ascii_types_directly_urdu_needs_clipboard(self):
        self.assertFalse(agent.needs_clipboard("Assalamualaikum, Talaash!"))
        self.assertTrue(agent.needs_clipboard("السلام علیکم"))
        self.assertTrue(agent.needs_clipboard("price Rs. ۵۰۰"))

    def test_paste_passes_text_via_environment_not_command(self):
        calls = {}

        class FakeGui:
            def hotkey(self, *keys):
                calls["hotkey"] = keys

        class Result:
            returncode = 0

        def fake_runner(cmd, env=None, check=None):
            calls["cmd"] = cmd
            calls["env_text"] = env["AGENT_CLIPBOARD_TEXT"]
            return Result()

        tricky = "'; Remove-Item C:\\ #"
        agent.paste_text(tricky, FakeGui(), runner=fake_runner)
        # The text itself never appears in the command string.
        self.assertNotIn(tricky, " ".join(calls["cmd"]))
        self.assertEqual(calls["env_text"], tricky)
        self.assertEqual(calls["hotkey"], ("ctrl", "v"))

    def test_failed_clipboard_write_never_pastes_stale_clipboard(self):
        # If Set-Clipboard fails, Ctrl+V would paste whatever was
        # copied earlier, which could be a password.
        pasted = []

        class FakeGui:
            def hotkey(self, *keys):
                pasted.append(keys)

        class Failed:
            returncode = 1

        with redirect_stdout(io.StringIO()):
            agent.paste_text("hello", FakeGui(),
                             runner=lambda *a, **k: Failed())

            def missing_powershell(*a, **k):
                raise OSError("powershell not found")

            agent.paste_text("hello", FakeGui(), runner=missing_powershell)
        self.assertEqual(pasted, [])


class SpeakText(unittest.TestCase):
    def test_speech_text_travels_via_environment_not_command(self):
        calls = {}

        def fake_popen(cmd, env=None):
            calls["cmd"] = cmd
            calls["env_text"] = env["AGENT_SPEAK_TEXT"]

        tricky = "done'); Remove-Item C:\\; $('x')"
        agent.speak_text(tricky, popen=fake_popen)
        self.assertNotIn(tricky, " ".join(calls["cmd"]))
        self.assertEqual(calls["env_text"], tricky)


class DryRun(unittest.TestCase):
    def test_dry_run_flag_spellings(self):
        # "True"/"YES" used to be ignored, so a rehearsal ran for
        # real. Any common truthy spelling must mean dry run.
        for value in ["1", "true", "True", "TRUE", " yes ", "on"]:
            with self.subTest(value=value):
                self.assertTrue(agent.is_dry_run(value))
        for value in ["", "0", "false", "no", "off"]:
            with self.subTest(value=value):
                self.assertFalse(agent.is_dry_run(value))

    def test_dry_run_executes_nothing(self):
        out = io.StringIO()
        with patch.object(agent, "DRY_RUN", True), \
                patch.object(agent.subprocess, "Popen") as popen, \
                patch.object(agent.webbrowser, "open") as browse, \
                redirect_stdout(out):
            agent.execute("open_app", "chrome")
            agent.execute("open_url", "https://example.com")
            agent.execute("run_shell", "calc")
        popen.assert_not_called()
        browse.assert_not_called()
        printed = out.getvalue()
        self.assertIn("dry run, not executed: open_app chrome", printed)
        self.assertIn("blocked:", printed)


if __name__ == "__main__":
    unittest.main()
