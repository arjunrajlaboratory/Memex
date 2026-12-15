import os
import pathlib
import stat
import tempfile
import unittest
from memex_bake import bake_file
from memex_init import (
    bake, parse_account_list, parse_streams, normalize_git_mode, normalize_provider,
    sources_config_yaml, stream_mcp, DEFAULT_STREAMS,
)

class TestBake(unittest.TestCase):
    def test_replaces_known_tokens(self):
        text = "email {{OWNER_PRIMARY_EMAIL}} name {{OWNER_NAME}}"
        out = bake(text, {"OWNER_PRIMARY_EMAIL": "a@b.com", "OWNER_NAME": "Jane Roe"})
        self.assertEqual(out, "email a@b.com name Jane Roe")

    def test_blank_answer_removes_token(self):
        self.assertEqual(bake("x {{OWNER_FORWARDING_EMAIL}} y", {"OWNER_FORWARDING_EMAIL": ""}), "x  y")

    def test_unknown_token_passes_through(self):
        # Templater note-creation tokens (e.g. {{YYYYMMDD}}) must survive init.
        self.assertEqual(bake("hi {{MYSTERY}}", {"OWNER_NAME": "x"}), "hi {{MYSTERY}}")

    def test_value_with_braces_not_re_expanded(self):
        # an answer value containing a token is NOT re-processed (single pass)
        self.assertEqual(bake("{{A}}", {"A": "{{B}}", "B": "z"}), "{{B}}")


class TestBakeFile(unittest.TestCase):
    def test_text_file_preserves_source_mode(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            src = root / "hook.sh"
            dst = root / "out" / "hook.sh"
            src.write_text("#!/usr/bin/env bash\necho {{TOKEN}}\n")
            os.chmod(src, 0o755)

            bake_file(src, dst, {"TOKEN": "ok"})

            self.assertEqual(dst.read_text(), "#!/usr/bin/env bash\necho ok\n")
            self.assertEqual(stat.S_IMODE(dst.stat().st_mode), 0o755)


class TestBakeSections(unittest.TestCase):
    """Optional-token PROSE: {{?TOKEN}}…{{/TOKEN}} keeps its span only when the
    answer is non-blank; {{^TOKEN}}…{{/TOKEN}} only when blank. This lets a blank
    optional answer drop the surrounding clause, not just the token (which would
    leave empty `` pairs / dangling words baked into the new vault)."""

    def test_positive_section_dropped_when_blank(self):
        tmpl = "`{{OWNER_PRIMARY_EMAIL}}` is primary{{?OWNER_FORWARDING_EMAIL}}; `{{OWNER_FORWARDING_EMAIL}}` forwards in{{/OWNER_FORWARDING_EMAIL}}."
        out = bake(tmpl, {"OWNER_PRIMARY_EMAIL": "a@b.com", "OWNER_FORWARDING_EMAIL": ""})
        self.assertEqual(out, "`a@b.com` is primary.")

    def test_positive_section_kept_and_baked_when_set(self):
        tmpl = "`{{OWNER_PRIMARY_EMAIL}}` is primary{{?OWNER_FORWARDING_EMAIL}}; `{{OWNER_FORWARDING_EMAIL}}` forwards in{{/OWNER_FORWARDING_EMAIL}}."
        out = bake(tmpl, {"OWNER_PRIMARY_EMAIL": "a@b.com", "OWNER_FORWARDING_EMAIL": "a@b.edu"})
        self.assertEqual(out, "`a@b.com` is primary; `a@b.edu` forwards in.")

    def test_negative_section_kept_when_blank(self):
        # the {{^TOKEN}} alternative — kept only when the token IS blank
        self.assertEqual(bake("{{^OWNER_FORWARDING_EMAIL}}complete{{/OWNER_FORWARDING_EMAIL}}",
                              {"OWNER_FORWARDING_EMAIL": ""}), "complete")

    def test_negative_section_dropped_when_set(self):
        self.assertEqual(bake("{{^OWNER_FORWARDING_EMAIL}}complete{{/OWNER_FORWARDING_EMAIL}}",
                              {"OWNER_FORWARDING_EMAIL": "a@b.edu"}), "")

    def test_paired_hedge_picks_one_branch(self):
        # the adjacent ?/^ pattern used for the "near-complete" / "complete" hedge
        tmpl = "**{{?OWNER_FORWARDING_EMAIL}}near-complete{{/OWNER_FORWARDING_EMAIL}}{{^OWNER_FORWARDING_EMAIL}}complete{{/OWNER_FORWARDING_EMAIL}}**"
        self.assertEqual(bake(tmpl, {"OWNER_FORWARDING_EMAIL": ""}), "**complete**")
        self.assertEqual(bake(tmpl, {"OWNER_FORWARDING_EMAIL": "a@b.edu"}), "**near-complete**")

    def test_sending_accounts_section_drops_when_blank(self):
        tmpl = "{{?OWNER_SENDING_ACCOUNTS}}Other accounts: `{{OWNER_SENDING_ACCOUNTS}}`.{{/OWNER_SENDING_ACCOUNTS}}"
        self.assertEqual(bake(tmpl, {"OWNER_SENDING_ACCOUNTS": ""}), "")
        self.assertEqual(
            bake(tmpl, {"OWNER_SENDING_ACCOUNTS": "a@b.edu,c@d.org"}),
            "Other accounts: `a@b.edu,c@d.org`.",
        )

    def test_whitespace_only_answer_counts_as_blank(self):
        self.assertEqual(bake("{{?X}}keep{{/X}}", {"X": "   "}), "")
        self.assertEqual(bake("{{^X}}keep{{/X}}", {"X": "   "}), "keep")

    def test_unknown_token_section_passes_through(self):
        # a section whose token is absent from answers survives intact, same rule
        # as bake()'s unknown-token pass-through (don't drop note-creation prose)
        self.assertEqual(bake("a{{?MYSTERY}}body{{/MYSTERY}}z", {"OWNER_NAME": "x"}),
                         "a{{?MYSTERY}}body{{/MYSTERY}}z")

    def test_section_body_can_span_newlines(self):
        tmpl = "{{^X}}line one\nline two{{/X}}"
        self.assertEqual(bake(tmpl, {"X": ""}), "line one\nline two")
        self.assertEqual(bake(tmpl, {"X": "v"}), "")

    def test_multiple_independent_sections(self):
        tmpl = "{{?X}}X{{/X}}-{{?Y}}Y{{/Y}}"
        self.assertEqual(bake(tmpl, {"X": "1", "Y": ""}), "X-")
        self.assertEqual(bake(tmpl, {"X": "", "Y": "1"}), "-Y")

class TestParseStreams(unittest.TestCase):
    def test_none_means_not_answered_falls_back_to_default(self):
        # key absent in answers.json -> use the default
        self.assertEqual(parse_streams(None), DEFAULT_STREAMS)

    def test_explicit_empty_stays_empty(self):
        # answered-but-empty (interview opt-out, or "STREAMS": "") -> no streams
        self.assertEqual(parse_streams(""), [])
        self.assertEqual(parse_streams([]), [])

    def test_comma_string(self):
        self.assertEqual(
            parse_streams("email,calendar,notion,jira"),
            ["email", "calendar", "notion", "jira"],
        )

    def test_list_with_whitespace_and_case(self):
        self.assertEqual(parse_streams([" Email ", "SLACK"]), ["email", "slack"])

    def test_drops_unknown_and_dedupes_preserving_order(self):
        self.assertEqual(parse_streams("calendar,bogus,email,email"),
                         ["calendar", "email"])

    def test_present_but_all_unknown_yields_empty(self):
        # a provided value is taken literally; unknown names drop to empty
        self.assertEqual(parse_streams("linear,airtable"), [])

class TestParseAccountList(unittest.TestCase):
    def test_comma_string_dedupes(self):
        self.assertEqual(parse_account_list("a@b.com, c@d.org, a@b.com"), ["a@b.com", "c@d.org"])

    def test_blank_means_empty(self):
        self.assertEqual(parse_account_list(""), [])
        self.assertEqual(parse_account_list(None), [])

class TestGitMode(unittest.TestCase):
    def test_defaults_and_valid(self):
        self.assertEqual(normalize_git_mode(None), "local")
        self.assertEqual(normalize_git_mode(""), "local")
        self.assertEqual(normalize_git_mode("REMOTE"), "remote")
        self.assertEqual(normalize_git_mode(" none "), "none")

    def test_invalid_falls_back_to_local(self):
        self.assertEqual(normalize_git_mode("svn"), "local")

class TestSourcesConfigYaml(unittest.TestCase):
    def test_enabled_flags_reflect_streams(self):
        out = sources_config_yaml(
            ["email", "slack"],
            "local",
            "2026-06-04",
            connected_email="jane@example.com",
            forwarding_email="",
            other_sending_accounts="jane@lab.example.edu,jane@hospital.example.org",
        )
        self.assertIn("email: { enabled: true, mcp: claude_ai_Gmail }", out)
        self.assertIn("slack: { enabled: true, mcp: claude_ai_Slack }", out)
        self.assertIn("calendar: { enabled: false,", out)
        self.assertIn("notion: { enabled: false, mcp: claude_ai_Notion }", out)
        self.assertIn("jira: { enabled: false, mcp: claude_ai_Atlassian }", out)
        self.assertIn("git_mode: local", out)
        self.assertIn("updated: 2026-06-04", out)
        self.assertIn('connected: "jane@example.com"', out)
        self.assertNotIn("gmail_connected", out)
        self.assertIn('forwarding_in: ""', out)
        self.assertIn('other_sending_accounts: ["jane@lab.example.edu", "jane@hospital.example.org"]', out)
        self.assertIn("Treat missing sent-mail evidence for them as", out)
        self.assertIn("source-native read-only verification block", out)

    def test_capture_lists_are_seeded_empty_in_frontmatter(self):
        out = sources_config_yaml(["email", "slack", "notion"], "local", "2026-12-15")
        frontmatter = out.split("---\n", 2)[1]
        for key in ("slack_always_read", "notion_bulk_sources", "notion_watch_pages"):
            self.assertIn(f"\n{key}: []\n", "\n" + frontmatter)
            self.assertIn(f"`{key}`", out.split("---\n", 2)[2])

    def test_calendar_carries_minimal_mode_when_enabled(self):
        out = sources_config_yaml(["calendar"], "remote", "2026-06-04")
        self.assertIn("mode: minimal", out)
        self.assertIn("calendar: { enabled: true,", out)
        self.assertIn("git_mode: remote", out)

    def test_optional_capture_streams_can_be_enabled(self):
        out = sources_config_yaml(["notion", "jira"], "local", "2026-08-11")
        self.assertIn("notion: { enabled: true, mcp: claude_ai_Notion }", out)
        self.assertIn("jira: { enabled: true, mcp: claude_ai_Atlassian }", out)
        self.assertIn("email: { enabled: false,", out)
        self.assertIn("slack: { enabled: false,", out)

    def test_sources_config_provider_google_default(self):
        out = sources_config_yaml(["email"], "local", "2026-07-24", connected_email="jane@example.com")
        self.assertIn('connected: "jane@example.com"', out)
        self.assertNotIn("gmail_connected", out)
        self.assertIn("provider: google", out)
        self.assertIn("mcp: claude_ai_Gmail", out)

    def test_sources_config_provider_microsoft(self):
        out = sources_config_yaml(
            ["email", "calendar"], "local", "2026-07-24",
            connected_email="jane@example.com", provider="microsoft",
        )
        self.assertIn("provider: microsoft", out)
        self.assertIn("mcp: claude_ai_Microsoft_365", out)
        self.assertIn("notion: { enabled: false, mcp: claude_ai_Notion }", out)
        self.assertIn("jira: { enabled: false, mcp: claude_ai_Atlassian }", out)
        self.assertNotIn("claude_ai_Gmail", out)
        self.assertNotIn("claude_ai_Google_Calendar", out)

    def test_provider_normalization(self):
        self.assertEqual(normalize_provider(None), "google")
        self.assertEqual(normalize_provider("MICROSOFT "), "microsoft")
        self.assertEqual(normalize_provider("outlook"), "google")   # unknown → default
        self.assertEqual(stream_mcp("microsoft")["email"], "claude_ai_Microsoft_365")
        # microsoft maps BOTH email and calendar to the one 365 connector
        self.assertEqual(stream_mcp("microsoft")["calendar"], "claude_ai_Microsoft_365")
        self.assertEqual(stream_mcp("google")["calendar"], "claude_ai_Google_Calendar")
        self.assertEqual(stream_mcp("google")["notion"], "claude_ai_Notion")
        self.assertEqual(stream_mcp("microsoft")["notion"], "claude_ai_Notion")
        self.assertEqual(stream_mcp("google")["jira"], "claude_ai_Atlassian")
        self.assertEqual(stream_mcp("microsoft")["jira"], "claude_ai_Atlassian")

class TestSeedSafety(unittest.TestCase):
    def test_seeds_skip_existing_files(self):
        import tempfile, pathlib
        from memex_bake import _write_seed_files, BakeResult
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp)
            (target / "log.md").write_text("# log\nPRECIOUS HISTORY\n")
            _write_seed_files(target, {"OWNER_NAME": "X"}, ["email"], "local", "2026-06-12", BakeResult())
            self.assertIn("PRECIOUS HISTORY", (target / "log.md").read_text())
            self.assertTrue((target / "index.md").exists())  # absent seeds still written

    def test_new_vault_opens_the_review_after_the_briefing(self):
        import tempfile, pathlib, re
        from memex_bake import _write_seed_files, BakeResult
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp)
            _write_seed_files(target, {"OWNER_NAME": "X"}, ["email"], "local", "2026-06-12", BakeResult())
            overrides = (target / "_config" / "overrides.md").read_text()
            self.assertRegex(overrides, re.compile(r"^briefing_open: review$", re.M))
            # An existing overrides file is never rewritten, so existing vaults keep asking once.
            (target / "_config" / "overrides.md").write_text("# mine\n")
            _write_seed_files(target, {"OWNER_NAME": "X"}, ["email"], "local", "2026-06-12", BakeResult())
            self.assertEqual((target / "_config" / "overrides.md").read_text(), "# mine\n")

class TestStripSectionsNested(unittest.TestCase):
    def test_cross_token_nesting_resolves(self):
        from memex_bake import strip_sections
        text = "{{?A}}a {{?B}}b{{/B}} c{{/A}}"
        self.assertEqual(strip_sections(text, {"A": "x", "B": ""}), "a  c")
        self.assertEqual(strip_sections(text, {"A": "x", "B": "y"}), "a b c")

class TestAnswersDefaults(unittest.TestCase):
    def test_blank_port_gets_example(self):
        from memex_bake import answers_with_defaults
        manifest = {"placeholders": [{"token": "QUARTZ_PORT", "example": "8181"}]}
        out = answers_with_defaults(manifest, {"QUARTZ_PORT": ""})
        self.assertEqual(out["QUARTZ_PORT"], "8181")

class TestAnswerDerivation(unittest.TestCase):
    def test_vault_path_and_slug_derived_from_target(self):
        import pathlib
        from memex_init import derive_path_answers
        answers = {"VAULT_PATH": "/somewhere/else", "VAULT_NAME": "", "CC_PROJECT_SLUG": ""}
        notes = derive_path_answers(answers, pathlib.Path("/tmp/my.vault"))
        self.assertEqual(answers["VAULT_PATH"], "/tmp/my.vault")
        self.assertEqual(answers["VAULT_NAME"], "my.vault")
        self.assertEqual(answers["CC_PROJECT_SLUG"], "-tmp-my-vault")
        self.assertTrue(any("VAULT_PATH" in n for n in notes))

    def test_slug_turns_every_non_alphanumeric_into_dash(self):
        # Claude Code slugs '-' ALL non-alphanumerics, including underscores.
        import pathlib
        from memex_init import derive_path_answers
        answers = {}
        derive_path_answers(answers, pathlib.Path("/tmp/my_vault"))
        self.assertEqual(answers["CC_PROJECT_SLUG"], "-tmp-my-vault")

class TestAnswerValidation(unittest.TestCase):
    def test_blank_required_and_bad_port_reported(self):
        from memex_init import validate_answers
        problems = validate_answers({"OWNER_NAME": "", "OWNER_PRIMARY_EMAIL": "a@b.co",
                                     "TIMEZONE": "UTC", "QUARTZ_PORT": "eight"})
        self.assertTrue(any("OWNER_NAME" in p for p in problems))
        self.assertTrue(any("QUARTZ_PORT" in p for p in problems))
        self.assertFalse(any("OWNER_PRIMARY_EMAIL" in p for p in problems))

    def test_port_range_enforced(self):
        from memex_init import validate_answers
        base = {"OWNER_NAME": "J", "OWNER_PRIMARY_EMAIL": "a@b.co", "TIMEZONE": "UTC"}
        self.assertTrue(any("QUARTZ_PORT" in p
                            for p in validate_answers({**base, "QUARTZ_PORT": "0"})))
        self.assertTrue(any("QUARTZ_PORT" in p
                            for p in validate_answers({**base, "QUARTZ_PORT": "70000"})))
        self.assertFalse(any("QUARTZ_PORT" in p
                             for p in validate_answers({**base, "QUARTZ_PORT": "8181"})))

    def test_bad_timezone_rejected_when_zoneinfo_available(self):
        try:
            import zoneinfo
            zoneinfo.ZoneInfo("UTC")
        except Exception:
            self.skipTest("zoneinfo/tzdata unavailable on this system")
        from memex_init import validate_answers
        problems = validate_answers({"OWNER_NAME": "J", "OWNER_PRIMARY_EMAIL": "a@b.co",
                                     "TIMEZONE": "Not/AZone"})
        self.assertTrue(any("TIMEZONE" in p for p in problems))

if __name__ == "__main__":
    unittest.main()
