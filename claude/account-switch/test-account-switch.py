#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///

"""Tests for account-switch.py with a fake Keychain and a temporary home."""

import argparse
import importlib.util
import io
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError

spec = importlib.util.spec_from_file_location(
    "account_switch", Path(__file__).with_name("account-switch.py")
)
sw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sw)

SW = {"accountUuid": "a-sw", "organizationUuid": "o-sw", "emailAddress": "me@work"}
PERSONAL = {"accountUuid": "a-me", "organizationUuid": "o-me", "emailAddress": "me@home"}
LOW = [{"kind": kind, "percentUsed": 20, "resetsAt": "2099-01-01T00:00:00Z"} for kind in sw.WINDOWS]


def login(token: str) -> dict:
    oauth = {"accessToken": f"at-{token}", "refreshToken": f"rt-{token}"}
    return {"claudeAiOauth": oauth, "trustedDeviceToken": f"td-{token}"}


def windows(five_hour: float, seven_day: float) -> list[dict]:
    return [
        {"kind": kind, "percentUsed": used, "resetsAt": "2099-01-01T00:00:00Z"}
        for kind, used in (("five_hour", five_hour), ("seven_day", seven_day))
    ]


class Home(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        home = Path(self.tmp.name)
        (home / ".claude").mkdir()
        self.keychain: dict[tuple[str, str], dict] = {}
        self.usage = LOW
        self.usage_by_token = {}
        patches = {
            "CLAUDE_DIR": home / ".claude",
            "CONFIG": home / ".claude.json",
            "STATE": home / ".claude/account-switch.json",
            "keychain_read": lambda service, account: self.keychain.get((service, account)),
            "keychain_write": self.keychain_write,
            "keychain_delete": lambda service, account: self.keychain.pop((service, account), None),
            "keychain_user": lambda: "me",
            "oauth_get": self.oauth_get,
        }
        for name, value in patches.items():
            patcher = mock.patch.object(sw, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def keychain_write(self, service: str, account: str, data: dict) -> None:
        self.keychain[(service, account)] = data

    def oauth_get(self, path: str, token: str) -> dict:
        if path == "usage":
            live = sw.access_token(self.keychain.get((sw.LIVE, "me"), {}))
            limits = self.usage_by_token.get(token, self.usage if token == live else LOW)
            return {
                limit["kind"]: {
                    "utilization": limit["percentUsed"],
                    "resets_at": limit.get("resetsAt"),
                }
                for limit in limits
            }

        for (service, _), data in self.keychain.items():
            if service == sw.SAVED and sw.access_token(data["login"]) == token:
                account = data["oauthAccount"]
                break
        else:
            account = self.live_account()

        return {
            "account": {"uuid": account["accountUuid"]},
            "organization": {"uuid": account["organizationUuid"]},
        }

    def log_in(self, account: dict, token: str) -> None:
        self.keychain[(sw.LIVE, "me")] = login(token) | {"mcpOAuth": {"server": "token"}}
        sw.CONFIG.write_text(json.dumps({"oauthAccount": account, "theme": "dark"}))

    def save(self, name: str, account: dict, token: str) -> None:
        self.keychain[(sw.SAVED, name)] = {"login": login(token), "oauthAccount": account}
        state = json.loads(sw.STATE.read_text()) if sw.STATE.exists() else {}
        names = state.setdefault("accounts", [])
        if name not in names:
            names.append(name)

        sw.STATE.write_text(json.dumps(state))

    def write_state(self, text: str) -> None:
        state = json.loads(text)
        if "accounts" not in state and sw.STATE.exists():
            state["accounts"] = json.loads(sw.STATE.read_text()).get("accounts", [])

        sw.STATE.write_text(json.dumps(state))

    def set_plan(self, name: str, kind: str, tier: str) -> None:
        saved = self.keychain[(sw.SAVED, name)]
        metadata = {"subscriptionType": kind, "rateLimitTier": tier}
        saved["login"]["claudeAiOauth"].update(metadata)
        if sw.same_account(saved["oauthAccount"], self.live_account()):
            self.keychain[(sw.LIVE, "me")]["claudeAiOauth"].update(metadata)

    def live_account(self) -> dict:
        return json.loads(sw.CONFIG.read_text())["oauthAccount"]


class SubscriptionTest(unittest.TestCase):
    def test_capacity_comes_from_login_metadata(self):
        for kind, tier, expected in (
            ("pro", "default_claude_pro", ("Pro", 1)),
            ("max", "default_claude_max_5x", ("Max 5x", 5)),
            ("max", "default_claude_max_20x", ("Max 20x", 20)),
            ("team", "default_raven", ("Team", 1.25)),
            ("team", "default_claude_max_5x", ("Team Premium", 6.25)),
            ("max", "unknown_future_tier", ("Max", 1)),
        ):
            with self.subTest(kind=kind, tier=tier):
                data = {"claudeAiOauth": {"subscriptionType": kind, "rateLimitTier": tier}}
                self.assertEqual(sw.subscription(data), expected)


class SwitchTest(Home):
    def setUp(self):
        super().setUp()
        self.save("sw", SW, "sw-old")
        self.save("personal", PERSONAL, "me")

    def test_switch_keeps_the_rotated_login_and_the_shared_fields(self):
        self.log_in(SW, "sw-rotated")

        self.assertTrue(sw.switch("personal"))

        self.assertEqual(self.keychain[(sw.SAVED, "sw")]["login"], login("sw-rotated"))
        live = self.keychain[(sw.LIVE, "me")]
        self.assertEqual(live, login("me") | {"mcpOAuth": {"server": "token"}})
        self.assertEqual(
            json.loads(sw.CONFIG.read_text()), {"oauthAccount": PERSONAL, "theme": "dark"}
        )
        self.assertFalse(sw.switch("personal"))

    def test_switch_refuses_an_unsaved_live_login(self):
        self.log_in({"accountUuid": "a-qh", "organizationUuid": "o-qh"}, "qh")

        with self.assertRaises(SystemExit):
            sw.switch("personal")

        self.assertEqual(
            self.keychain[(sw.LIVE, "me")]["claudeAiOauth"], login("qh")["claudeAiOauth"]
        )

    def test_switch_refuses_tokens_of_another_account_than_the_config_names(self):
        self.log_in(SW, "me")  # ~/.claude.json says sw, the Keychain holds personal's tokens

        with self.assertRaises(SystemExit):
            sw.switch("personal")

        self.assertEqual(self.keychain[(sw.SAVED, "sw")]["login"], login("sw-old"))
        self.assertEqual(self.live_account(), SW)

    def test_failed_switch_restores_the_live_login(self):
        self.log_in(SW, "sw")
        before = self.keychain[(sw.LIVE, "me")]

        with (
            mock.patch.object(sw, "set_config_account", side_effect=[SystemExit("disk"), None]),
            self.assertRaises(SystemExit),
        ):
            sw.switch("personal")

        self.assertEqual(self.keychain[(sw.LIVE, "me")], before)

    def test_other_profiles_are_left_alone(self):
        self.log_in(SW, "sw")
        with (
            mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": "/elsewhere"}),
            mock.patch("sys.argv", ["x", "use", "personal"]),
        ):
            self.assertRaises(SystemExit, sw.main)

        self.assertEqual(self.live_account(), SW)


class PollTest(Home):
    def setUp(self):
        super().setUp()
        self.log_in(SW, "sw")

    def fail(self, reading: dict, now: float, error: sw.UsageUnavailable) -> None:
        with (
            mock.patch.object(sw.time, "time", return_value=now),
            mock.patch.object(sw, "oauth_get", side_effect=error),
            self.assertRaises(sw.UsageUnavailable),
        ):
            sw.poll_usage(SW, "at-sw", reading)

    def test_a_failed_request_waits_for_its_retry_delay(self):
        reading = {}
        self.fail(reading, 1000, sw.UsageUnavailable("throttled", 300))
        self.assertEqual(reading["usageRetryAt"], 1300)
        with (
            mock.patch.object(sw.time, "time", return_value=1299),
            mock.patch.object(sw, "oauth_get") as request,
        ):
            self.assertIsNone(sw.poll_usage(SW, "at-sw", reading))
            request.assert_not_called()

        with mock.patch.object(sw.time, "time", return_value=1300):
            self.assertEqual(sw.poll_usage(SW, "at-sw", reading), LOW)

    def test_rate_limits_grow_the_backoff_up_to_its_cap(self):
        reading, now = {}, 1000
        for delay in (300, 450, 675, 1012.5, 1518.75, 1800, 1800):
            self.fail(reading, now, sw.UsageUnavailable("HTTP 429", rate_limited=True))
            self.assertEqual(reading["usageRetryAt"], now + delay)
            now += delay

    def test_rate_limit_respects_a_server_delay_longer_than_the_backoff_cap(self):
        reading = {"usageBackoff": 1518.75}
        self.fail(reading, 1000, sw.UsageUnavailable("HTTP 429", 3600, rate_limited=True))
        self.assertEqual(reading["usageRetryAt"], 4600)
        self.assertEqual(reading["usageBackoff"], 1800)

    def test_success_clears_the_backoff_and_error(self):
        reading = {"usageBackoff": 1800, "usageError": "HTTP 429"}
        with mock.patch.object(sw.time, "time", return_value=1000):
            self.assertEqual(sw.poll_usage(SW, "at-sw", reading), LOW)

        self.assertNotIn("usageBackoff", reading)
        self.assertNotIn("usageError", reading)
        self.assertEqual(reading["usageRetryAt"], 1060)
        self.fail(reading, 1060, sw.UsageUnavailable("HTTP 429", rate_limited=True))
        self.assertEqual(reading["usageRetryAt"], 1360)

    def test_other_errors_do_not_grow_the_backoff(self):
        reading = {}
        self.fail(reading, 1000, sw.UsageUnavailable("HTTP 401"))
        self.assertNotIn("usageBackoff", reading)
        self.assertEqual(reading["usageError"], "HTTP 401")
        self.assertEqual(reading["usageRetryAt"], 1060)

    def test_a_token_of_another_account_is_not_read_as_this_ones(self):
        self.save("sw", SW, "sw-old")
        with (
            mock.patch.object(sw, "oauth_get", wraps=self.oauth_get) as request,
            self.assertRaisesRegex(sw.UsageUnavailable, "disagree"),
        ):
            sw.poll_usage(PERSONAL, "at-sw-old", {})

        self.assertEqual(request.call_count, 1)

    def test_malformed_answers_keep_the_last_reading(self):
        profile = self.oauth_get("profile", "at-sw")
        for answers in (
            [{}],
            [{"account": []}],
            [{"account": {"uuid": "a-sw"}, "organization": {}}],
            [profile, {}],
            [profile, {"five_hour": {"utilization": 20, "resets_at": "bad"}}],
            [profile, {"five_hour": {"utilization": float("nan")}}],
            [profile, {"five_hour": {"utilization": "20"}}],
            [profile, {"five_hour": None}],
        ):
            with self.subTest(answers=answers):
                reading = {"limits": LOW, "checkedAt": 900}
                with (
                    mock.patch.object(sw, "oauth_get", side_effect=answers),
                    self.assertRaises(sw.UsageUnavailable),
                ):
                    sw.poll_usage(SW, "at-sw", reading)

                self.assertEqual(reading["limits"], LOW)


class StatusTest(Home):
    def setUp(self):
        super().setUp()
        self.save("sw", SW, "sw-old")
        self.save("personal", PERSONAL, "me")
        self.log_in(SW, "sw-live")

    def status(self, now: float = 1000) -> str:
        with (
            mock.patch.object(sw.time, "time", return_value=now),
            mock.patch("sys.stdout", new_callable=io.StringIO) as stdout,
        ):
            sw.cmd_status(None)

        return stdout.getvalue()

    def test_status_reads_both_accounts_with_the_latest_live_token_without_switching(self):
        original = self.oauth_get

        def request(path, token):
            if path == "usage":
                return {
                    "seven_day": {
                        "utilization": 87.5 if token == "at-sw-live" else 100,
                        "resets_at": "1970-01-01T02:00:00Z",
                    },
                    "five_hour": {"utilization": 30, "resets_at": "1970-01-01T01:00:00Z"},
                }

            return original(path, token)

        before = dict(self.keychain)
        with mock.patch.object(sw, "oauth_get", side_effect=request) as get:
            output = self.status()

        self.assertIn("* sw: me@work [Unknown]\n    Weekly: 12.5% left, resets", output)
        self.assertIn("  personal: me@home [Unknown]\n    Weekly: 0% left, resets", output)
        self.assertIn("(in 1h 43m)", output)
        self.assertIn("5-hour: 70% left", output)
        self.assertEqual(
            [call.args[1] for call in get.call_args_list], ["at-sw-live"] * 2 + ["at-me"] * 2
        )
        self.assertEqual(self.keychain, before)
        self.assertEqual(self.live_account(), SW)
        state = json.loads(sw.STATE.read_text())
        self.assertNotIn("at-sw-live", json.dumps(state))
        self.assertNotIn("at-me", json.dumps(state))

    def test_one_unavailable_account_does_not_hide_the_other(self):
        original = self.oauth_get

        def request(path, token):
            if token == "at-sw-live":
                raise sw.UsageUnavailable("HTTP 401")

            return original(path, token)

        with mock.patch.object(sw, "oauth_get", side_effect=request):
            output = self.status()

        self.assertIn("Weekly: remaining unknown", output)
        self.assertIn("HTTP 401", output)
        self.assertIn("  personal: me@home [Unknown]\n    Weekly: 80% left", output)

    def test_failed_refresh_keeps_the_last_reading_and_its_age(self):
        self.status()
        with mock.patch.object(
            sw, "oauth_get", side_effect=sw.UsageUnavailable("network unavailable")
        ):
            output = self.status(1120)

        self.assertIn("Weekly: 80% left", output)
        self.assertIn("(2m ago)", output)
        self.assertIn("network unavailable; showing saved data", output)
        self.assertIn("Next attempt after", output)
        state = json.loads(sw.STATE.read_text())
        self.assertEqual(state["usage"]["sw"]["checkedAt"], 1000)

    def test_status_waits_the_poll_interval_between_requests(self):
        self.status()
        with mock.patch.object(sw, "oauth_get") as get:
            output = self.status(1001)

        get.assert_not_called()
        self.assertIn("Weekly: 80% left", output)

    def test_status_shows_a_rate_limit_and_when_it_can_retry(self):
        for now in (1000, 1001, 1300):
            with mock.patch.object(
                sw, "oauth_get", side_effect=sw.UsageUnavailable("HTTP 429", rate_limited=True)
            ):
                output = self.status(now)

            self.assertIn("HTTP 429", output)
            self.assertIn("Next attempt after", output)

    def test_expired_window_is_unknown_until_a_successful_refresh(self):
        self.usage = [{"kind": "seven_day", "percentUsed": 99, "resetsAt": "1970-01-01T00:20:00Z"}]
        self.status()
        with mock.patch.object(
            sw, "oauth_get", side_effect=sw.UsageUnavailable("HTTP 429", rate_limited=True)
        ):
            output = self.status(1300)

        self.assertIn("Weekly: remaining unknown, last reset", output)
        self.assertIn("(passed)", output)
        self.assertNotIn("1% left", output)
        self.assertNotIn("100% left", output)

    def test_old_shared_retry_state_moves_to_the_live_account(self):
        self.write_state(
            json.dumps(
                {
                    "verifiedLogin": SW,
                    "usageError": "HTTP 429",
                    "usageBackoff": 300,
                    "usageRetryAt": 1300,
                }
            )
        )
        with mock.patch.object(sw, "oauth_get", wraps=self.oauth_get) as get:
            output = self.status()

        self.assertIn("Weekly: remaining unknown", output)
        self.assertIn("HTTP 429", output)
        self.assertEqual([call.args[1] for call in get.call_args_list], ["at-me", "at-me"])
        state = json.loads(sw.STATE.read_text())
        self.assertEqual(state["usage"]["sw"]["usageBackoff"], 300)
        self.assertNotIn("usageRetryAt", state)

    def test_a_replaced_saved_account_cannot_inherit_another_accounts_usage(self):
        self.status()
        replacement = PERSONAL | {"accountUuid": "a-new"}
        self.save("personal", replacement, "new")
        with mock.patch.object(sw, "oauth_get", side_effect=sw.UsageUnavailable("HTTP 401")):
            output = self.status(1001)

        personal = output.split("  personal:", 1)[1]
        self.assertIn("Weekly: remaining unknown", personal)
        self.assertNotIn("80% left", personal)
        self.assertNotIn("Checked", personal)

    def test_a_keychain_failure_does_not_hide_other_accounts(self):
        original = sw.keychain_read

        def read(service, account):
            if service == sw.SAVED and account == "personal":
                raise SystemExit("Keychain unavailable")

            return original(service, account)

        with mock.patch.object(sw, "keychain_read", side_effect=read):
            output = self.status()

        self.assertIn("Weekly: 80% left", output)
        self.assertIn("personal: Keychain unavailable", output)

    def test_a_missing_access_token_is_reported_per_account(self):
        self.keychain[(sw.SAVED, "personal")]["login"] = {}
        output = self.status()
        self.assertIn("Weekly: 80% left", output)
        self.assertIn("Account usage unavailable: no access token", output)

    def test_status_shows_subscription_and_normalized_reserve(self):
        self.set_plan("sw", "team", "default_raven")
        self.set_plan("personal", "max", "default_claude_max_20x")
        self.usage_by_token = {"at-sw-live": windows(99, 17), "at-me": windows(14, 97)}
        output = self.status()
        self.assertIn("[Team]", output)
        self.assertIn("Reserve: ~1.25 Pro units (estimate)", output)
        self.assertIn("[Max 20x]", output)
        self.assertIn("Reserve: ~60 Pro units (estimate)", output)


class CliTest(unittest.TestCase):
    def test_no_command_defaults_to_status_and_explicit_commands_still_dispatch(self):
        for argv, command in (([], "status"), (["status"], "status"), (["use", "me"], "use")):
            with (
                self.subTest(argv=argv),
                mock.patch.dict(os.environ, {}, clear=True),
                mock.patch("sys.argv", ["claude-switch", *argv]),
                mock.patch.object(sw, f"cmd_{command}") as handler,
            ):
                sw.main()
                self.assertEqual(handler.call_args.args[0].command, command)

    def test_help_uses_public_name_without_running_status(self):
        with (
            mock.patch("sys.argv", ["account-switch.py", "--help"]),
            mock.patch("sys.stdout", new_callable=io.StringIO) as output,
            mock.patch.object(sw, "cmd_status") as status,
            self.assertRaises(SystemExit) as error,
        ):
            sw.main()

        self.assertEqual(error.exception.code, 0)
        self.assertIn("usage: claude-switch", output.getvalue())
        self.assertIn("defaults to status", output.getvalue())
        status.assert_not_called()


class AddTest(Home):
    def add(self, name, account, token):
        self.log_in(account, token)
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            sw.cmd_add(argparse.Namespace(name=name, source=None))

    def test_arbitrary_names_keep_addition_order_and_work_with_use_and_status(self):
        third = {"accountUuid": "a-third", "organizationUuid": "o-third"}
        names = ["Работа", 'Personal "Max"', "third-account"]
        for name, account in zip(names, [SW, PERSONAL, third]):
            self.add(name, account, name)

        self.assertEqual(json.loads(sw.STATE.read_text())["accounts"], names)
        with mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            sw.cmd_use(argparse.Namespace(name=names[0]))
            sw.cmd_status(None)

        self.assertEqual(self.live_account(), SW)
        text = output.getvalue()
        self.assertLess(text.index(names[0] + ":"), text.index(names[1] + ":"))
        self.assertLess(text.index(names[1] + ":"), text.index(names[2] + ":"))

    def test_empty_registry_starts_with_the_first_added_name(self):
        self.assertEqual(sw.account_names(), [])
        self.write_state(json.dumps({"usage": {"unused": {"checkedAt": 42}}}))
        self.add("first", SW, "sw")
        state = json.loads(sw.STATE.read_text())
        self.assertEqual(state["accounts"], ["first"])
        self.assertEqual(state["usage"], {"unused": {"checkedAt": 42}})

    def test_resaving_the_same_account_updates_tokens_without_reordering(self):
        self.add("first", SW, "sw")
        self.add("second", PERSONAL, "me")
        self.add("first", SW, "new")
        self.assertEqual(json.loads(sw.STATE.read_text())["accounts"], ["first", "second"])
        self.assertEqual(self.keychain[(sw.SAVED, "first")]["login"], login("new"))

    def test_add_refuses_to_overwrite_another_account_without_any_writes(self):
        self.add("me", PERSONAL, "personal")
        self.log_in(SW, "work")
        before = sw.STATE.read_bytes()
        with (
            mock.patch.object(sw, "keychain_write") as write,
            mock.patch.object(sw, "keychain_delete") as delete,
            self.assertRaisesRegex(SystemExit, "claude-switch rename me NEW_NAME"),
        ):
            sw.cmd_add(argparse.Namespace(name="me", source=None))

        write.assert_not_called()
        delete.assert_not_called()
        self.assertEqual(sw.STATE.read_bytes(), before)
        self.assertEqual(self.keychain[(sw.SAVED, "me")]["login"], login("personal"))
        self.assertEqual(self.live_account(), SW)

    def test_add_refuses_an_occupied_keychain_name_missing_from_registry(self):
        self.keychain[(sw.SAVED, "me")] = {"login": login("personal"), "oauthAccount": PERSONAL}
        self.log_in(SW, "work")
        with self.assertRaisesRegex(SystemExit, "already belongs to another account"):
            sw.cmd_add(argparse.Namespace(name="me", source=None))

        self.assertFalse(sw.STATE.exists())
        self.assertEqual(self.keychain[(sw.SAVED, "me")]["login"], login("personal"))

    def test_duplicate_login_cannot_be_registered_under_another_name(self):
        self.add("first", SW, "sw")
        with self.assertRaises(SystemExit) as error:
            sw.cmd_add(argparse.Namespace(name="new work", source=None))

        self.assertEqual(
            str(error.exception),
            "This login is already saved as first.\n"
            "Open a Claude Code session for this profile, run /login and sign into "
            "another account, then retry:\n  claude-switch add 'new work'",
        )

        self.assertEqual(json.loads(sw.STATE.read_text())["accounts"], ["first"])
        self.assertNotIn((sw.SAVED, "new work"), self.keychain)

    def test_cli_accepts_unicode_names_and_rejects_empty_or_control_names(self):
        with (
            mock.patch.dict(os.environ, {}, clear=True),
            mock.patch("sys.argv", ["claude-switch", "add", "Работа Max"]),
            mock.patch.object(sw, "cmd_add") as add,
        ):
            sw.main()
            self.assertEqual(add.call_args.args[0].name, "Работа Max")

        for name in ("", "  ", "line\nbreak", "null\0byte"):
            with self.subTest(name=name), self.assertRaises(argparse.ArgumentTypeError):
                sw.account_name(name)

    def test_add_from_a_profile_moves_its_login(self):
        profile = Path(self.tmp.name) / ".claude-sw"
        profile.mkdir()
        (profile / ".claude.json").write_text(json.dumps({"oauthAccount": SW}))
        item = sw.profile_item(profile)
        self.keychain[(item, "me")] = login("sw") | {"mcpOAuth": {"server": "token"}}

        sw.cmd_add(argparse.Namespace(name="sw", source=str(profile)))
        self.assertEqual(
            self.keychain[(sw.SAVED, "sw")], {"login": login("sw"), "oauthAccount": SW}
        )
        self.assertNotIn((item, "me"), self.keychain)
        self.assertEqual(list(profile.iterdir()), [profile / ".claude.json"])

    def test_profile_item_matches_claude_code(self):
        # The name Claude Code 2.1.292 gives ~/.claude-sw's login, seen in the Keychain.
        item = sw.profile_item(Path("/Users/user/.claude-sw"))
        self.assertEqual(item, "Claude Code-credentials-4f691c5c")


class RenameTest(Home):
    def rename(self, old="me", new="sw"):
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            sw.cmd_rename(argparse.Namespace(old=old, new=new))

    def test_rename_keeps_place_usage_and_credentials_without_touching_live_login(self):
        self.save("before", PERSONAL, "personal")
        self.save("me", SW, "saved-work")
        self.save("after", {"accountUuid": "other", "organizationUuid": "other"}, "other")
        self.log_in(SW, "live-work")
        self.write_state(json.dumps({"usage": {"me": {"checkedAt": 42}}}))
        config = sw.CONFIG.read_bytes()
        live = self.keychain[(sw.LIVE, "me")]
        self.rename(new="Работа Max")

        state = json.loads(sw.STATE.read_text())
        self.assertEqual(state["accounts"], ["before", "Работа Max", "after"])
        self.assertEqual(state["usage"], {"Работа Max": {"checkedAt": 42}})
        self.assertEqual(self.keychain[(sw.SAVED, "Работа Max")]["login"], login("saved-work"))
        self.assertNotIn((sw.SAVED, "me"), self.keychain)
        self.assertEqual(self.keychain[(sw.LIVE, "me")], live)
        self.assertEqual(sw.CONFIG.read_bytes(), config)

    def test_rename_refuses_occupied_names_without_changes(self):
        self.save("me", SW, "work")
        self.save("sw", PERSONAL, "personal")
        before = sw.STATE.read_bytes()
        with (
            mock.patch.object(sw, "keychain_write") as write,
            mock.patch.object(sw, "keychain_delete") as delete,
            self.assertRaisesRegex(SystemExit, "already in use"),
        ):
            self.rename()

        write.assert_not_called()
        delete.assert_not_called()
        self.assertEqual(sw.STATE.read_bytes(), before)

    def test_rename_does_not_inherit_stale_target_state(self):
        self.save("me", SW, "work")
        self.write_state(json.dumps({"usage": {"sw": {"checkedAt": 42}}}))
        self.rename()
        state = json.loads(sw.STATE.read_text())
        self.assertEqual(state["usage"], {})

    def test_rename_refuses_orphan_keychain_target(self):
        self.save("me", SW, "work")
        self.keychain[(sw.SAVED, "sw")] = {"login": login("personal"), "oauthAccount": PERSONAL}
        with self.assertRaisesRegex(SystemExit, "already in use"):
            self.rename()

        self.assertEqual(self.keychain[(sw.SAVED, "sw")]["login"], login("personal"))

    def test_rename_missing_source_and_same_name(self):
        self.save("me", SW, "work")
        before = sw.STATE.read_bytes()
        with self.assertRaisesRegex(SystemExit, "not a saved account"):
            self.rename(old="missing")

        with mock.patch.object(sw, "keychain_write") as write:
            self.rename(new="me")

        write.assert_not_called()
        self.assertEqual(sw.STATE.read_bytes(), before)

    def test_rename_rolls_back_after_registry_write_failure(self):
        self.save("me", SW, "work")
        before = sw.STATE.read_bytes()
        with (
            mock.patch.object(sw, "write_state", side_effect=OSError("disk full")),
            self.assertRaisesRegex(OSError, "disk full"),
        ):
            self.rename()

        self.assertEqual(sw.STATE.read_bytes(), before)
        self.assertEqual(self.keychain[(sw.SAVED, "me")]["login"], login("work"))
        self.assertNotIn((sw.SAVED, "sw"), self.keychain)

    def test_rename_rolls_back_after_source_delete_failure(self):
        self.save("me", SW, "work")
        before = json.loads(sw.STATE.read_text())

        def delete(service, name):
            self.keychain.pop((service, name), None)
            if name == "me":
                raise OSError("delete failed")

        with (
            mock.patch.object(sw, "keychain_delete", side_effect=delete),
            self.assertRaisesRegex(OSError, "delete failed"),
        ):
            self.rename()

        self.assertEqual(json.loads(sw.STATE.read_text()), before)
        self.assertEqual(self.keychain[(sw.SAVED, "me")]["login"], login("work"))
        self.assertNotIn((sw.SAVED, "sw"), self.keychain)

    def test_rename_cleans_partial_target_write_and_dispatches_cli(self):
        self.save("me", SW, "work")
        before = sw.STATE.read_bytes()
        write = sw.keychain_write

        def fail(service, name, payload):
            write(service, name, payload)
            if name == "sw":
                raise OSError("write failed")

        with (
            mock.patch.object(sw, "keychain_write", side_effect=fail),
            self.assertRaisesRegex(OSError, "write failed"),
        ):
            self.rename()

        self.assertEqual(sw.STATE.read_bytes(), before)
        self.assertNotIn((sw.SAVED, "sw"), self.keychain)
        with (
            mock.patch.dict(os.environ, {}, clear=True),
            mock.patch("sys.argv", ["claude-switch", "rename", "me", "Работа Max"]),
            mock.patch.object(sw, "cmd_rename") as rename,
        ):
            sw.main()

        self.assertEqual(
            vars(rename.call_args.args[0]), {"command": "rename", "old": "me", "new": "Работа Max"}
        )


class LockTest(Home):
    def test_stale_lock_is_taken_and_a_live_one_waited_for(self):
        lock = sw.CLAUDE_DIR / ".oauth_refresh.lock"
        lock.mkdir()
        os.utime(lock, (time.time() - 120, time.time() - 120))
        with sw.dir_lock(lock, time.monotonic() + 1):
            self.assertTrue(lock.is_dir())

        self.assertFalse(lock.exists())

        lock.mkdir()
        with self.assertRaises(SystemExit), sw.dir_lock(lock, time.monotonic() + 0.3):
            pass

        self.assertTrue(lock.exists())


class KeychainTest(unittest.TestCase):
    def test_names_with_quotes_use_arguments_instead_of_interactive_commands(self):
        name = 'Работа "Max" \\ account'
        data = {"login": login("secret")}
        with (
            mock.patch.object(sw.subprocess, "run", return_value=mock.Mock(returncode=0)) as run,
            mock.patch.object(sw, "keychain_read", return_value=data),
        ):
            sw.keychain_write(sw.SAVED, name, data)

        args = run.call_args.args[0]
        self.assertEqual(args[:2], ["security", "add-generic-password"])
        self.assertEqual(args[args.index("-a") + 1], name)
        self.assertIsNone(run.call_args.kwargs["input"])


class UsageTest(unittest.TestCase):
    def test_api_contract(self):
        response = mock.MagicMock()
        response.__enter__.return_value = io.StringIO('{"five_hour":{"utilization":97}}')
        opener = mock.Mock()
        opener.open.return_value = response
        with mock.patch.object(sw, "build_opener", return_value=opener):
            self.assertEqual(sw.oauth_get("usage", "secret")["five_hour"]["utilization"], 97)

        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.anthropic.com/api/oauth/usage")
        self.assertEqual(request.get_header("Authorization"), "Bearer secret")
        self.assertEqual(request.get_header("Anthropic-beta"), "oauth-2025-04-20")
        self.assertEqual(opener.open.call_args.kwargs["timeout"], 5)

    def test_http_errors_preserve_retry_after_and_identify_rate_limits(self):
        for code, delay in ((429, 600), (403, 600), (401, 60), (500, 60)):
            error = HTTPError(
                "https://api.anthropic.com", code, "failed", {"Retry-After": "600"}, None
            )
            opener = mock.Mock()
            opener.open.side_effect = error
            with (
                self.subTest(code=code),
                mock.patch.object(sw, "build_opener", return_value=opener),
                self.assertRaises(sw.UsageUnavailable) as raised,
            ):
                sw.oauth_get("usage", "secret")

            self.assertEqual(raised.exception.retry_after, delay)
            self.assertEqual(raised.exception.rate_limited, code == 429)
            self.assertNotIn("secret", str(raised.exception))

    def test_retry_after_supports_seconds_dates_and_invalid_values(self):
        self.assertEqual(sw.retry_delay("120", 0), 120)
        self.assertEqual(sw.retry_delay("Thu, 01 Jan 1970 00:05:00 GMT", 60), 240)
        self.assertEqual(sw.retry_delay(None, 0), 300)
        self.assertEqual(sw.retry_delay("garbage", 0), 300)
        self.assertEqual(sw.retry_delay("nan", 0), 300)


if __name__ == "__main__":
    unittest.main()
