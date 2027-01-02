import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout, redirect_stderr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "skills", "unbot", "scripts", "unbot.py")
FIX = os.path.join(HERE, "fixtures")
sys.path.insert(0, os.path.dirname(SCRIPT))

import unbot  # noqa: E402

DASH = "—"

# One sentence that must trigger each per-hit rule.
RULE_SAMPLES = {
    "PHR015": "The answer is simple: customers want choice.",
    "PHR016": "The cabin offers a quiet retreat for two.",
    "PHR017": "That assumption is load-bearing for the plan.",
    "RES001": "Certainly! Here is the plan for next week.",
    "RES002": "Read the [report](https://example.com/a?utm_source=chatgpt.com) first.",
    "RES003": "Please contact [Your Name] before Friday.",
    "RES004": "In this article, we will explore how caching works.",
    "PHR001": "It's not just a database, it's a way of thinking.",
    "PHR002": "It's worth noting that the cache is cold on boot.",
    "PHR003": "In today's fast-paced world, every team needs backups.",
    "PHR004": "In conclusion, the migration went well.",
    "PHR005": "Let that sink in for a moment before we continue.",
    "PHR006": "Caching plays a pivotal role in our response times.",
    "PHR007": "The team shipped the fix in a day, highlighting its commitment to users.",
    "PHR008": "No setup. No config. Just results.",
    "PHR009": "We changed one header. The result? Pages load twice as fast.",
    "VOC001": "We delve into the scheduler internals below.",
    "VOC002": "The new API is robust and easy to call.",
    "VOC003": "The test passed. Moreover, it ran in two seconds.",
    "VOC004": "The results were truly surprising to the team.",
    "VOC005": "We added a flag in order to skip the slow tests.",
    "PUN001": "The fix was small " + DASH + " one line in the router.",
    "PUN004": "- ✅ Fast builds on every commit",
    "HYP001": "Our dashboard gives you unparalleled visibility into costs.",
    "HYP002": "Experts agree that tabs beat spaces in every editor.",
    "HYP003": "We are one of the leading suppliers in the region.",
    # added in 1.2
    "RES008": "Search the d\u200bocs before you ask.",
    "RES009": "Let me think through this carefully. The release is on Monday.",
    "VOC008": "She couldn't help but laugh at the sign on the door.",
    # added in 1.1
    "RES005": "While specific details about her early career are limited, she likely studied in Paris.",
    "RES006": "The table below compares the three plans by price.",
    "RES007": "Would you like me to turn this into a slide deck?",
    "PHR010": "Caching cuts repeat work. That's the real win.",
    "PHR011": "The real question is whether teams can adapt.",
    "PHR012": "Is it worth the price? Honestly? It depends on how often you use it.",
    "PHR013": "I'm not saying documentation doesn't matter, but the agent ignores it.",
    "PHR014": "Point it at a folder. No configuration file needed.",
    "VOC006": "The change could potentially slow down cold starts.",
    "VOC007": "Gallery 825 serves as the exhibition space for the school.",
    "PUN008": "The report is high-quality and ready to send.",
    "PUN009": "- **Performance:** Performance improved with the new index.",
    "STR007": "She noted the door. She noted the lock on it. She filed both away.",
    "STR008": "## Performance\n\nSpeed matters.\n\nWhen a page is slow, people leave before it loads.",
    "HYP004": "The institute opened in 1989, a pivotal moment for regional statistics.",
    "HYP005": "The town sits in a breathtaking valley two hours from the coast.",
    "HYP006": "Her views have been cited in The New York Times, BBC, Financial Times, and The Hindu.",
    "HYP007": "He was associated with the leadership of the company until 2019.",
}

# Rules that count only next to a stronger tell; their samples are checked in strict mode.
STRICT = unbot.Config({"strict": True})

CLEAN = [
    "They found two load-bearing walls and one beam.",
    "He offers a discount to students and invites friends over on Fridays.",
    "It was a clear, simple answer and nobody argued.",
    "The land is worth more than the house.",
    "We cut the build from nine minutes to four by caching the dependency layer.",
    "The parser reads 120 MB per second on a 2021 laptop.",
    "Sam bakes the first batch at 4am, before the ovens are needed for bread.",
    "Run the tests before you push. They take about two minutes.",
    "The underscore character separates words in identifiers.",
    "Release the mutex unlock before the channel send.",
    "Not only do we fix bugs here, but we also publish the roadmap.",
    "It searches many files at once, highlighting matches with color and full Unicode support.",
    "The report is a high-quality summary of the quarter.",
    "Click the arrow to open the menu. The menu lists every project.",
    "Tables show the plans side by side; pick one and click Buy.",
]


def slurp(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def fixture(name):
    return slurp(os.path.join(FIX, name))


def audit_text(text, kind="md", cfg=None):
    doc = unbot.Doc("t." + kind, text, kind)
    return doc, unbot.audit_doc(doc, cfg or unbot.Config())


def rules_in(text, kind="md"):
    return {f["rule"] for f in audit_text(text, kind)[1]}


def run_cli(*args, stdin=None):
    p = subprocess.run([sys.executable, SCRIPT, *args], input=stdin, capture_output=True, text=True,
                       encoding="utf-8", cwd=ROOT, env=dict(os.environ, NO_COLOR="1"))
    return p.returncode, p.stdout, p.stderr


class TestRules(unittest.TestCase):
    def test_every_hit_rule_has_a_sample(self):
        hit_rules = {r for r, v in unbot.RULES.items() if v[2] == "hit"}
        self.assertEqual(hit_rules, set(RULE_SAMPLES))

    def test_each_sample_fires_its_rule(self):
        for rule, text in RULE_SAMPLES.items():
            with self.subTest(rule=rule):
                self.assertIn(rule, {f["rule"] for f in audit_text(text, cfg=STRICT)[1]})

    def test_clean_sentences_fire_nothing(self):
        for text in CLEAN:
            with self.subTest(text=text):
                self.assertEqual(rules_in(text), set())

    def test_rules_are_documented(self):
        with open(os.path.join(ROOT, "skills", "unbot", "references", "rules.md"), encoding="utf-8") as fh:
            doc = fh.read()
        for rule in unbot.RULES:
            with self.subTest(rule=rule):
                self.assertIn("### %s" % rule, doc)

    def test_curly_apostrophes(self):
        self.assertIn("PHR003", rules_in("In today’s fast-paced world, data matters."))

    def test_allow_words(self):
        cfg = unbot.Config({"allow_words": ["robust"]})
        _, fs = audit_text("The new API is robust and easy to call.", cfg=cfg)
        self.assertEqual(fs, [])

    def test_extra_words(self):
        cfg = unbot.Config({"extra_words": ["synergize"]})
        _, fs = audit_text("We synergize the teams every quarter.", cfg=cfg)
        self.assertEqual([f["rule"] for f in fs], ["VOC001"])

    def test_disable(self):
        cfg = unbot.Config({"disable": ["VOC002"]})
        _, fs = audit_text("The new API is robust and easy to call.", cfg=cfg)
        self.assertEqual(fs, [])


class TestMasking(unittest.TestCase):
    def test_code_urls_and_suppression_are_ignored(self):
        doc, fs = audit_text(fixture("code-readme.md"))
        self.assertEqual(fs, [], [f["rule"] for f in fs])

    def test_unclosed_brackets_comments_and_tags_are_quick(self):
        start = time.time()
        for text in ("[" * 60000, "<!--" * 30000, "![" * 40000):
            self.assertEqual(len(unbot.mask_markdown(text)), len(text))
        for text in ("<!--" * 30000, "<script " * 15000, "<pre>" * 20000):
            self.assertEqual(len(unbot.mask_html(text)), len(text))
        self.assertLess(time.time() - start, 20)

    def test_comments_and_code_are_masked(self):
        self.assertEqual(unbot.mask_markdown("a <!-- b --> c <!-- d --> e").split(), ["a", "c", "e"])
        self.assertEqual(unbot.mask_html("a <SCRIPT>b</script > c <pre>d</pre> e").split(), ["a", "c", "e"])

    def test_masked_text_keeps_offsets(self):
        text = fixture("ai-post.md")
        self.assertEqual(len(unbot.mask_markdown(text)), len(text))
        html = fixture("landing.html")
        self.assertEqual(len(unbot.mask_html(html)), len(html))

    def test_line_numbers(self):
        doc, fs = audit_text("Line one is fine.\n\nWe delve into it here.\n")
        self.assertEqual([(f["rule"], f["line"]) for f in fs], [("VOC001", 3)])

    def test_html_entities_and_script(self):
        text = fixture("landing.html")
        doc, fs = audit_text(text, "html")
        rules = {f["rule"] for f in fs}
        self.assertIn("PHR003", rules)
        self.assertIn("PUN001", rules)
        self.assertIn("PUN003", rules)
        for f in fs:
            self.assertNotIn("const msg", f["excerpt"])
        self.assertFalse(any("leverage" in f["match"] for f in fs))

    def test_disable_region(self):
        text = "<!-- unbot-disable -->\nWe delve here.\n<!-- unbot-enable -->\n\nWe delve again.\n"
        doc, fs = audit_text(text)
        self.assertEqual([f["line"] for f in fs], [5])

    def test_disable_file(self):
        self.assertEqual(audit_text("<!-- unbot-disable-file -->\nWe delve here.\n")[1], [])


class TestFalsePositives(unittest.TestCase):
    """Shapes that real, human-written READMEs use. None of these should drag a README below B."""

    SHORT_README = """# tinyq

A small job queue for Python.

## Install

Run pip install tinyq.

## Usage

Create a queue, then call put and get.

## Configuration

Set TINYQ_URL to your Redis address.

## Testing

Run pytest from the repo root.

## Contributing

Pull requests are welcome!

## Support

Open an issue if something breaks!

## License

MIT. Have fun!
"""

    def test_short_heading_heavy_readme(self):
        doc, fs = audit_text(self.SHORT_README)
        self.assertEqual([f["rule"] for f in fs], [])

    def test_doc_rules_need_a_real_sample(self):
        short = "\n\n".join(["The cache warms on boot and serves reads from memory."] * 6)
        rules = rules_in(short)
        for rule in ("STR002", "STR003", "STR005", "PUN007"):
            self.assertNotIn(rule, rules)

    def test_bold_link_resource_list(self):
        text = "\n".join("- **[Docs %d](https://example.com/%d)**: guides and reference." % (i, i) for i in range(5))
        self.assertNotIn("PUN003", rules_in(text))

    def test_three_bold_label_items_are_not_enough(self):
        text = "- **Speed:** fast builds.\n- **Safety:** no data races.\n- **Reach:** runs everywhere.\n"
        self.assertNotIn("PUN003", rules_in(text))

    def test_editorial_tails_with_lists_still_caught(self):
        self.assertIn("PHR007", rules_in("Our platform scales with you, fostering collaboration, transparency, and growth."))
        self.assertIn("PHR007", rules_in("Data is encrypted at rest, ensuring peace of mind."))


class TestScoring(unittest.TestCase):
    def report(self, name):
        cfg = unbot.Config()
        return unbot.run_audit([os.path.join(FIX, name)], cfg)

    def test_human_post_scores_a(self):
        r = self.report("human-post.md")
        self.assertGreaterEqual(r["summary"]["score"], 90)
        self.assertEqual(r["summary"]["grade"], "A")

    def test_ai_post_scores_f_and_is_gated(self):
        r = self.report("ai-post.md")
        self.assertEqual(r["summary"]["grade"], "F")
        self.assertTrue(r["summary"]["gated"])
        self.assertLessEqual(r["summary"]["score"], 20)
        rules = {f["rule"] for f in r["findings"]}
        for rule in ("RES001", "RES004", "PHR001", "PHR002", "PHR003", "PHR004", "PHR007", "PHR008",
                     "VOC001", "PUN003", "STR001", "STR006"):
            self.assertIn(rule, rules)

    def test_chat_paste_gates(self):
        r = self.report("chat-paste.md")
        rules = {f["rule"] for f in r["findings"]}
        self.assertTrue({"RES001", "RES002", "RES003"} <= rules)
        self.assertLessEqual(r["summary"]["score"], unbot.GATE_CAP)

    def test_score_is_monotonic(self):
        base = "We moved the build cache to the runner and cut CI time from nine minutes to four. " * 10
        clean = unbot.score_findings(audit_text(base)[1], audit_text(base)[0].words)["score"]
        dirty_text = base + " We leverage a robust, seamless pipeline. Moreover, it is truly transformative."
        d, fs = audit_text(dirty_text)
        dirty = unbot.score_findings(fs, d.words)["score"]
        self.assertGreater(clean, dirty)

    def test_doc_rules(self):
        para = "Short one. " + " ".join(["The build ran on the old runner and took nine minutes."] * 30)
        self.assertIn("STR002", rules_in(para))
        heads = "\n\n".join("## The Big Shiny Section Number %d\n\nA line." % i for i in range(4))
        self.assertIn("PUN006", rules_in(heads))
        dashes = " ".join(["It worked " + DASH + " mostly."] * 6)
        self.assertIn("PUN002", rules_in(dashes))


class TestFix(unittest.TestCase):
    def fix(self, text, kind="md"):
        doc = unbot.Doc("t." + kind, text, kind)
        return unbot.apply_edits(doc.text, unbot.plan_fixes(doc, unbot.Config()))

    def test_dash_contexts(self):
        self.assertEqual(self.fix("We fixed one thing " + DASH + " the cache."), "We fixed one thing: the cache.")
        self.assertEqual(self.fix("The cache " + DASH + " which was cold " + DASH + " failed first."),
                         "The cache, which was cold, failed first.")
        self.assertEqual(self.fix("It works " + DASH + " and it is fast on old laptops too."),
                         "It works, and it is fast on old laptops too.")
        self.assertEqual(self.fix("- **Speed** " + DASH + " pages load in under a second on 3G."),
                         "- **Speed**: pages load in under a second on 3G.")
        self.assertEqual(self.fix("<p>More than storage &mdash; a home.</p>", "html"), "<p>More than storage: a home.</p>")

    def test_dash_next_to_code_keeps_code(self):
        self.assertEqual(self.fix("Run `make` " + DASH + " it builds everything."), "Run `make`: it builds everything.")

    def test_throat_clearing_and_closers(self):
        self.assertEqual(self.fix("It's important to note that the cache is cold."), "The cache is cold.")
        self.assertEqual(self.fix("In conclusion, ship it."), "Ship it.")
        mid = "We ship today, and it's worth noting that tests pass."
        self.assertEqual(self.fix(mid), mid)

    def test_wordy(self):
        self.assertEqual(self.fix("We utilize caching in order to save time."), "We use caching to save time.")
        self.assertEqual(self.fix("Utilizing the cache helps."), "Using the cache helps.")

    def test_artifacts(self):
        out = self.fix(fixture("chat-paste.md"))
        self.assertNotIn("utm_source", out)
        self.assertIn("story/123?ref=home", out)
        self.assertNotIn("oaicite", out)
        self.assertIn("with 12 staff. Contact", out)

    def test_code_untouched_and_idempotent(self):
        text = fixture("code-readme.md")
        self.assertEqual(self.fix(text), text)
        once = self.fix(fixture("ai-post.md"))
        self.assertEqual(self.fix(once), once)

    def test_nested_and_indented_code_untouched(self):
        # A ``` line inside a ```` block, and 4-space indented code, are code (#7).
        nested = "Intro.\n\n````md\n```bash\necho \"in order to build\"\n```\n````\n"
        self.assertEqual(self.fix(nested), nested)
        tilde = "~~~~\n~~~\nin order to build\n~~~\n~~~~\n"
        self.assertEqual(self.fix(tilde), tilde)
        indented = "Run this:\n\n    print(\"a in order to b\")\n\nDone.\n"
        self.assertEqual(self.fix(indented), indented)
        # Prose after the code block is still fixed.
        self.assertIn("We met to talk.", self.fix(nested + "\nWe met in order to talk.\n"))

    def test_list_continuation_is_prose(self):
        # Indented text under a list item is a paragraph, not code, so it still gets fixed.
        out = self.fix("- First item\n\n    We met in order to talk.\n")
        self.assertIn("We met to talk.", out)

    def test_cli_write_keeps_crlf(self):
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "win.md")
            with open(p, "w", encoding="utf-8", newline="") as fh:
                fh.write("In conclusion, ship it.\r\n\r\nDone.\r\n")
            run_cli("fix", p, "--write")
            with open(p, "rb") as fh:
                self.assertEqual(fh.read(), b"Ship it.\r\n\r\nDone.\r\n")
        finally:
            shutil.rmtree(tmp)

    def test_cli_write_skips_non_utf8(self):
        raw = b"Caf\xe9 owners met in order to talk.\n"
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "l1.md")
            with open(p, "wb") as fh:
                fh.write(raw)
            code, _, err = run_cli("fix", p, "--write")
            self.assertEqual(code, 0)
            self.assertIn("not valid UTF-8", err)
            with open(p, "rb") as fh:
                self.assertEqual(fh.read(), raw)
        finally:
            shutil.rmtree(tmp)

    def test_cli_humanize_write_skips_non_utf8(self):
        raw = b"Caf\xe9 owners met to talk.\n"
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "l1.md")
            with open(p, "wb") as fh:
                fh.write(raw)
            options = os.path.join(tmp, "options.json")
            with open(options, "w", encoding="utf-8") as fh:
                json.dump({"paragraphs": []}, fh)
            code, _, err = run_cli("humanize", p, "--apply", options, "--write", "--quiet")
            self.assertEqual(code, 1)
            self.assertIn("not valid UTF-8", err)
            with open(p, "rb") as fh:
                self.assertEqual(fh.read(), raw)
        finally:
            shutil.rmtree(tmp)

    def test_bom_front_matter_untouched(self):
        text = "\ufeff---\ntitle: \"Setup in order to deploy\"\n---\n\nHello there.\n"
        self.assertEqual(self.fix(text), text)

    def test_cli_write_keeps_bom(self):
        front = b"\xef\xbb\xbf---\ntitle: \"Setup in order to deploy\"\n---\n\n"
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "bom.md")
            with open(p, "wb") as fh:
                fh.write(front + b"We met in order to talk.\n")
            run_cli("fix", p, "--write")
            with open(p, "rb") as fh:
                self.assertEqual(fh.read(), front + b"We met to talk.\n")
        finally:
            shutil.rmtree(tmp)

    def test_cli_write(self):
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "post.md")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("It's important to note that we utilize caching " + DASH + " a lot.\n")
            code, out, _ = run_cli("fix", p)
            self.assertEqual(code, 0)
            self.assertIn("Dry run", out)
            self.assertIn(DASH, slurp(p))
            run_cli("fix", p, "--write")
            self.assertEqual(slurp(p), "We use caching: a lot.\n")
        finally:
            shutil.rmtree(tmp)


class TestCLI(unittest.TestCase):
    def test_version(self):
        code, out, _ = run_cli("--version")
        self.assertIn(unbot.VERSION, out)

    def test_text_report(self):
        code, out, _ = run_cli("audit", "tests/fixtures/human-post.md")
        self.assertEqual(code, 0)
        self.assertIn("Human score", out)
        self.assertIn("/100  A", out)

    def test_default_command_is_audit(self):
        code, out, _ = run_cli("tests/fixtures/human-post.md")
        self.assertIn("Human score", out)

    def test_fail_under(self):
        code, _, err = run_cli("audit", "tests/fixtures/ai-post.md", "--fail-under", "70")
        self.assertEqual(code, 1)
        self.assertIn("below", err)

    def test_json_and_sarif(self):
        _, out, _ = run_cli("audit", "tests/fixtures/*", "--format", "json")
        data = json.loads(out)
        self.assertEqual(data["summary"]["files"], 5)
        self.assertTrue(all("fix" in f for f in data["findings"]))
        _, out, _ = run_cli("audit", "tests/fixtures/ai-post.md", "--format", "sarif")
        sarif = json.loads(out)
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertTrue(sarif["runs"][0]["results"])

    def test_sarif_keeps_leading_dot(self):
        paths = {".github/x.md": ".github/x.md", "./.github/x.md": ".github/x.md", "././a.md": "a.md", "../x": "../x"}
        for path, uri in paths.items():
            report = {"findings": [{"rule": "VOC005", "path": path, "line": 1, "column": 1}]}
            result = json.loads(unbot.render_sarif(report))["runs"][0]["results"][0]
            self.assertEqual(result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"], uri, path)

    def test_markdown_and_github(self):
        _, out, _ = run_cli("audit", "tests/fixtures/ai-post.md", "--format", "md")
        self.assertTrue(out.startswith("## unbot:"))
        _, out, _ = run_cli("audit", "tests/fixtures/ai-post.md", "--format", "github")
        self.assertIn("::error file=tests/fixtures/ai-post.md", out)

    def test_stdin(self):
        code, out, _ = run_cli("audit", "--stdin", "--format", "json", stdin="We delve into it.\n")
        self.assertEqual(json.loads(out)["findings"][0]["rule"], "VOC001")

    def test_badge(self):
        _, out, _ = run_cli("badge", "tests/fixtures/human-post.md")
        self.assertRegex(out, r"^\[!\[unbot A \d+/100\]\(https://img\.shields\.io/badge/unbot-A%20\d+%2F100-2ea44f")

    def test_guard_insert_and_update(self):
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "AGENTS.md")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("# Agents\n\nUse tabs.\n")
            run_cli("guard", "--write", p)
            run_cli("guard", "--write", p)
            text = slurp(p)
            self.assertEqual(text.count(unbot.GUARD_START), 1)
            self.assertTrue(text.startswith("# Agents\n\nUse tabs.\n"))
        finally:
            shutil.rmtree(tmp)

    def test_explain_and_rules(self):
        code, out, _ = run_cli("explain", "pun001")
        self.assertEqual(code, 0)
        self.assertIn("Em dash", out)
        _, out, _ = run_cli("rules", "--format", "json")
        self.assertEqual(len(json.loads(out)), len(unbot.RULES))


class TestHumanizerPatterns(unittest.TestCase):
    """Patterns from Wikipedia's "Signs of AI writing", as catalogued by blader/humanizer."""

    def test_split_and_clipped_contrasts(self):
        self.assertIn("PHR001", rules_in("This does not mean every choice is equal. It means no outside system decides."))
        self.assertIn("PHR001", rules_in("The options come from the selected item, no guessing."))
        self.assertNotIn("PHR001", rules_in("Pay monthly, no credit card required."))

    def test_staged_candor_needs_sentence_start(self):
        self.assertIn("PHR012", rules_in("Look, the build is slow on old laptops."))
        self.assertEqual(rules_in("State what the thing is and move on. We look, at times, for faster ways."), set())

    def test_repeated_closer_line(self):
        text = "Caching cuts repeat work.\n\nThat helps.\n\nRetries hide outages.\n\nThat helps.\n"
        self.assertIn("STR009", rules_in(text))

    def test_repeated_rows_in_tables_are_not_closers(self):
        text = "| Tool | Time |\n|---|---|\n| rg | 1s |\n\nText.\n\n| Tool | Time |\n|---|---|\n| ag | 2s |\n"
        self.assertNotIn("STR009", rules_in(text))

    def test_horizontal_rule_between_every_section(self):
        text = "\n\n---\n\n".join("## Part %d\n\nSome words about part %d go here." % (i, i) for i in range(4))
        self.assertIn("PUN010", rules_in(text))
        self.assertNotIn("PUN010", rules_in("---\ntitle: x\n---\n\n## One\n\nText.\n\n## Two\n\nText.\n\n## Three\n\nText.\n"))

    def test_curly_quotes_mixed_with_straight(self):
        text = 'He said “ship it” and she said "wait". We delve into it.'
        self.assertIn("PUN011", rules_in(text))
        self.assertNotIn("PUN011", rules_in("He said “ship it” and she said “wait”."))

    def test_echoed_label_ignores_name_lists(self):
        self.assertNotIn("PUN009", rules_in("- **Marco Ippolito** <marco@example.com>\n- **Rod Vagg** <rod@example.com>\n"))

    def test_names_are_not_vocabulary(self):
        self.assertEqual(rules_in("See the Kubernetes Enhancements repo for proposals."), set())
        self.assertIn("VOC002", rules_in("## A Robust New Engine\n\nIt is fast."))

    def test_inflated_significance_alongside_word_rules(self):
        found = rules_in("The institute opened in 1989, a pivotal moment for statistics.")
        self.assertTrue({"HYP004", "VOC002"} <= found, found)


class TestWeakAndQuotes(unittest.TestCase):
    def test_lone_weak_tell_is_not_reported(self):
        self.assertEqual(rules_in("The fix was small " + DASH + " one line in the router."), set())
        self.assertEqual(rules_in("The report is high-quality and ready to send."), set())

    def test_weak_tell_counts_next_to_a_strong_one(self):
        found = rules_in("We delve into the fix " + DASH + " one line in the router.")
        self.assertEqual(found, {"VOC001", "PUN001"})

    def test_two_weak_tells_count_together(self):
        self.assertEqual(rules_in("The report is high-quality and the plan is long-term."), {"PUN008"})

    def test_strict_reports_everything(self):
        cfg = unbot.Config({"strict": True})
        _, fs = audit_text("The fix was small " + DASH + " one line.", cfg=cfg)
        self.assertEqual([f["rule"] for f in fs], ["PUN001"])

    def test_quoted_phrases_are_discussed_not_used(self):
        self.assertEqual(rules_in('Cut "Let that sink in" and "I hope this helps" from every draft.'), set())
        self.assertEqual(rules_in("Words like “delve” and “tapestry” give it away."), set())
        self.assertIn("RES002", rules_in('Read "the [docs](https://a.example/?utm_source=chatgpt.com)" first.'))

    def test_fix_leaves_quoted_dashes(self):
        doc = unbot.Doc("t.md", 'He wrote "fast ' + DASH + ' and cheap" in the notes.', "md")
        self.assertEqual(unbot.plan_fixes(doc, unbot.Config()), [])


class TestModes(unittest.TestCase):
    def test_informal_needs_two_different_tells(self):
        cfg = unbot.Config({"register": "informal"})
        _, fs = audit_text("lol this app is the worst. we delve into nothing.", cfg=cfg)
        self.assertEqual(fs, [])
        _, fs = audit_text("Let that sink in. We delve into nothing here.", cfg=cfg)
        self.assertEqual({f["rule"] for f in fs}, {"PHR005", "VOC001"})
        _, fs = audit_text("I hope this helps!", cfg=cfg)
        self.assertEqual({f["rule"] for f in fs}, {"RES001"})

    def test_sample_with_dashes_allows_dashes(self):
        d = tempfile.mkdtemp()
        try:
            sample = os.path.join(d, "me.md")
            with open(sample, "w", encoding="utf-8") as fh:
                fh.write(("I write with dashes " + DASH + " lots of them " + DASH + " because I like asides. ") * 5)
            cfg = unbot.Config({"strict": True})
            unbot._apply_sample(cfg, sample)
            self.assertTrue({"PUN001", "PUN002"} <= cfg.disable)
            code, out, _ = run_cli("audit", "--stdin", "--strict", "--sample", sample, "--format", "json",
                                   stdin="It was small " + DASH + " one line.")
            self.assertEqual(json.loads(out)["findings"], [])
        finally:
            shutil.rmtree(d)

    def test_fix_new_rules(self):
        doc = unbot.Doc("t.md", 'The report is high-quality. He said “go” and "stop".', "md")
        out = unbot.apply_edits(doc.text, unbot.plan_fixes(doc, unbot.Config()))
        self.assertEqual(out, 'The report is high quality. He said "go" and "stop".')
        doc = unbot.Doc("t.md", "A high-quality report.", "md")
        self.assertEqual(unbot.plan_fixes(doc, unbot.Config()), [])


class TestVerify(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def write(self, name, text):
        path = os.path.join(self.d, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_example_pair_keeps_every_fact(self):
        r = unbot.run_verify(os.path.join(ROOT, "docs", "examples", "before.md"),
                             os.path.join(ROOT, "docs", "examples", "after.md"), unbot.Config())
        self.assertEqual(r["facts"]["dropped"], [])
        self.assertLess(r["before"]["score"], 10)
        self.assertGreaterEqual(r["after"]["score"], 90)

    def test_negative_margin_keeps_its_sign(self):
        b = self.write("before.md", "Margin was −5%.")
        a = self.write("after.md", "Margin was 5%.")
        result = unbot.run_verify(b, a, unbot.Config())["facts"]
        self.assertEqual([x["value"] for x in result["dropped"]], ["-5%"])
        self.assertEqual([x["value"] for x in result["added"]], ["5%"])
        a = self.write("after.md", "Margin was -5%.")
        self.assertFalse(unbot.run_verify(b, a, unbot.Config())["facts"]["dropped"])

    def test_changed_number_and_new_name_fail(self):
        b = self.write("b.md", "In today's fast-paced world, Acme cut costs by 40% for 1,200 teams.\n\nRun `acme init`.\n")
        a = self.write("a.md", "Acme cut costs by 45% for 1,200 teams, and Stripe uses it.\n\nRun `acme init`.\n")
        r = unbot.run_verify(b, a, unbot.Config())
        self.assertEqual([(x["kind"], x["value"]) for x in r["facts"]["dropped"]], [("number", "40%")])
        self.assertIn(("name", "Stripe"), [(x["kind"], x["value"]) for x in r["facts"]["added"]])
        code, out, _ = run_cli("verify", b, a)
        self.assertEqual(code, 1)
        self.assertIn("FAIL", out)

    def test_protected_content_and_chat_params(self):
        b = self.write("b.md", "See the [docs](https://a.example/d?utm_source=chatgpt.com). Run `x --fast`.\n")
        a = self.write("a.md", "See the [docs](https://a.example/d). Run `x --slow`.\n")
        r = unbot.run_verify(b, a, unbot.Config())
        self.assertEqual(r["facts"]["dropped"], [])
        self.assertEqual(r["protected"], ["code blocks or inline code changed"])

    def test_pass_and_json(self):
        b = self.write("b.md", "It's worth noting that Acme ships on 3 May.\n")
        a = self.write("a.md", "Acme ships on 3 May.\n")
        code, out, _ = run_cli("verify", b, a, "--format", "json")
        self.assertEqual(code, 0, out)
        data = json.loads(out)
        self.assertEqual(data["result"], "pass")
        self.assertEqual(data["after"]["score"], 100)

    def shifts(self, before, after):
        r = unbot.run_verify(self.write("b.md", before + "\n"), self.write("a.md", after + "\n"), unbot.Config())
        return [(x["kind"], x["change"], x["value"]) for x in r["meaning"]]

    def test_meaning_shifts_are_listed_but_do_not_fail(self):
        self.assertIn(("certainty", "lost", "may"), self.shifts("The migration may break old plugins.", "The migration breaks old plugins."))
        self.assertIn(("negation", "lost", "not"), self.shifts("We did not lose any customer backups.", "We lost customer backups."))
        self.assertIn(("limit", "lost", "only"), self.shifts("Only admins can see the billing page.", "Admins can see the billing page."))
        self.assertIn(("negation", "added", "can't"), self.shifts("Admins can see the billing page.", "Admins can't see the billing page."))
        code, out, _ = run_cli("verify", os.path.join(self.d, "b.md"), os.path.join(self.d, "a.md"))
        self.assertEqual(code, 0, out)
        self.assertIn("Meaning", out)

    def test_meaning_ignores_rewording_and_dropped_contrasts(self):
        self.assertEqual(self.shifts("We checked the logs. We restarted the worker.", "We checked the logs, then restarted the worker."), [])
        self.assertEqual(self.shifts("It's not just a faster build tool, it's saving teams hours.", "The faster build tool is saving teams hours."), [])


class TestInvisible(unittest.TestCase):
    def fixed(self, text):
        d = unbot.Doc("a.md", text, "md")
        return unbot.apply_edits(text, unbot.plan_fixes(d, unbot.Config()))

    def test_fix_removes_them_and_changes_nothing_visible(self):
        out = self.fixed("Search\u200b the do\u00adcs\u2060 first.\n")
        self.assertIn("Search the docs first.", out[0] if isinstance(out, tuple) else out)

    def test_scripts_emoji_and_code_are_left_alone(self):
        for text in ("\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645\u200f\n",
                     "Our \U0001F468\u200d\U0001F469\u200d\U0001F467 plan starts Monday.\n",
                     "Run `a\u200bb` now.\n", "\ufeffHello there.\n"):
            d = unbot.Doc("a.md", text, "md")
            self.assertEqual([f for f in unbot.audit_doc(d, unbot.Config()) if f["rule"] == "RES008"], [], ascii(text))


class TestCompare(unittest.TestCase):
    AI = ("The platform serves as a comprehensive solution for modern organizations, enabling teams to streamline collaboration. "
          "Its implementation delivers measurable improvements across departments, reducing operational complexity significantly. "
          "Additionally, the integration supports security, scalability, and performance, ensuring long-term organizational resilience. "
          "Continuous optimization strengthens stakeholder engagement, creating opportunities for sustainable development. ") * 3
    HUMAN = ("I got the thing working on Tuesday. It took me most of the weekend and a couple of late nights before that, because the "
             "wiring in the garage is older than I am and nobody ever wrote down which switch goes to what. So I made a map. "
             "My neighbour came over and said I was mad to do it myself, and he's probably right, but he also wanted to know what it "
             "cost. Not much. ") * 3

    def off(self, text, genre="personal"):
        return {r["trait"] for r in unbot.compare_human(unbot.human_traits([("a.md", text)]), genre) if r["status"] == "off"}

    def test_ai_draft_is_off_and_human_text_is_not(self):
        self.assertTrue({"long_words", "abstract_nouns", "ing_tails", "plain_verbs", "sentence_variation"} <= self.off(self.AI))
        self.assertEqual(self.off(self.HUMAN), set())

    def test_every_genre_covers_every_trait_in_order(self):
        for genre, ranges in unbot.HUMAN_RANGES.items():
            self.assertEqual(set(ranges), {t[0] for t in unbot.HUMAN_TRAITS}, genre)
            for lo, mid, hi, _ in ranges.values():
                self.assertTrue(lo <= mid <= hi)

    def test_command(self):
        d = tempfile.mkdtemp()
        try:
            path = os.path.join(d, "a.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.AI)
            code, out, _ = run_cli("compare", path, "--genre", "news", "--format", "json")
            self.assertEqual(code, 0)
            self.assertGreaterEqual(json.loads(out)["off"], 3)
            self.assertIn("8 in 10 people", run_cli("compare", path)[1])
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("Too short.")
            self.assertEqual(run_cli("compare", path)[0], 2)
        finally:
            shutil.rmtree(d)

    def test_doc_rules_from_the_comparison(self):
        filler = "The crew met at six and went through the list of jobs one at a time before anyone touched a tool. " * 20
        tails = ("The new desk opened in May, making it easier to find help. " "Two people run it, allowing the others to rest. "
                 "They log each call, giving us a record. " "Notes go in one place, helping the night team. ")
        self.assertIn("STR010", rules_in(filler + tails))
        self.assertNotIn("STR010", rules_in(filler))
        self.assertIn("STR011", rules_in(filler + "Together we can build a brighter future for the whole team."))


class TestStyle(unittest.TestCase):
    """The style reading, the notes and the rebuild checks added in 1.3."""

    EXAMPLE = os.path.join(ROOT, "skills", "unbot", "references", "rebuild.md")

    def example(self):
        parts = re.findall(r"(?:^> ?.*\n)+", slurp(self.EXAMPLE), re.M)
        return [re.sub(r"^> ?", "", p, flags=re.M) for p in parts[:2]]

    def style(self, text, path="t.md"):
        return unbot.style_of(unbot.Doc(path, text))

    def test_clean_assistant_text_is_not_called_human(self):
        draft, rewrite = self.example()
        r = audit_text(draft)
        self.assertEqual(rules_in(draft), set(), r)
        self.assertEqual(self.style(draft)["band"], "assistant")
        self.assertEqual(self.style(rewrite)["band"], "people")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.md")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(draft)
            s = unbot.run_audit([p], unbot.Config())["summary"]
            self.assertEqual(s["grade"], "A")
            self.assertNotEqual(s["verdict"], "Reads human")
            self.assertEqual(run_cli("audit", p)[0], 0)
            code, _, err = run_cli("audit", p, "--fail-style")
            self.assertEqual(code, 1)
            self.assertIn("--fail-style", err)

    def test_habits_point_at_lines(self):
        st = self.style(self.example()[0])
        self.assertTrue(st["habits"])
        self.assertTrue(any(h["lines"] for h in st["habits"]))
        self.assertTrue(all("%s" not in h["advice"] and "%%" not in h["advice"] for h in st["habits"]))

    def test_every_weight_agrees_with_its_advice(self):
        # Advice says "use more" for traits people use more, "use fewer" for the rest. A sign flip after retraining would reverse it.
        people_use_more = {"plain_verbs", "have_to", "quantity", "modals", "time_words", "if", "parentheses", "length_variation",
                           "long_sentences", "neighbours"}
        for k, (_, sd, w) in unbot.STYLE_MODEL.items():
            self.assertGreater(sd, 0)
            if k in unbot.STYLE_ADVICE and abs(w) > 0.02:
                self.assertEqual(w < 0, k in people_use_more, k)

    def test_model_covers_the_features(self):
        self.assertEqual(set(unbot.STYLE_MODEL), set(unbot.style_features(["One two three. Four five six seven."])))
        self.assertEqual(sorted(unbot.STYLE_PEOPLE)[0], unbot.STYLE_MIN_WORDS)
        for curve in unbot.STYLE_PEOPLE.values():
            points = [x for _, x in curve]
            self.assertEqual(points, sorted(points))
        for words in (100, 137, 300, 5000):
            low, high = unbot._style_percentile(-50, words), unbot._style_percentile(50, words)
            self.assertEqual((low, high), (1, 99))

    def test_not_measured(self):
        self.assertIsNone(self.style("Short text."))
        self.assertIsNone(self.style("Der Hund lief durch den Wald und suchte seinen Ball, aber er fand ihn nicht. " * 12))
        self.assertIsNone(self.style("```\n" + "the cat and the dog sat on the mat in the sun\n" * 30 + "```\n"))

    def test_reference_pages_are_skipped_with_a_reason(self):
        page = "".join("## Part %d\n\nRun the thing and read the log.\n\n- one option of the tool\n\n" % i for i in range(20))
        doc = unbot.Doc("README.md", page)
        self.assertIsNone(unbot.style_of(doc))
        self.assertIn("reference page", unbot.style_skip(doc))

    def test_notes_give_facts_not_wording(self):
        draft = self.example()[0]
        notes = unbot.draft_notes(unbot.Doc("t.md", draft))
        facts = {f for n in notes for f in n["facts"]}
        self.assertLessEqual({"Tally", "3", "7", "14", "12", "$8", "iOS", "March"}, facts)
        self.assertIn("may", notes[-1]["limits"])
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.md")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(draft)
            code, out, _ = run_cli("notes", p)
            self.assertEqual(code, 0)
            self.assertNotIn("overwhelming", out)
            code, out, _ = run_cli("notes", p, "--format", "json")
            self.assertEqual(len(json.loads(out)["passages"]), 3)

    def test_notes_mark_repeats(self):
        line = "Backups run every night and copy the database to a second region.\n\n"
        notes = unbot.draft_notes(unbot.Doc("t.md", line + "Restores take an hour with support on the call.\n\n" + line))
        self.assertEqual([n["repeats_line"] for n in notes], [None, None, 1])

    def test_verify_measures_reused_wording(self):
        draft, rewrite = self.example()
        a, b = unbot.Doc("a.md", draft), unbot.Doc("b.md", rewrite)
        self.assertEqual(unbot.wording_kept(a, a), 100)
        self.assertLess(unbot.wording_kept(a, b), 15)

    def test_verify_ignores_apostrophe_style_and_possessives(self):
        with tempfile.TemporaryDirectory() as d:
            p, q = os.path.join(d, "a.md"), os.path.join(d, "b.md")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("Today I\u2019m reading Eric Carle\u2019s book.\n")
            with open(q, "w", encoding="utf-8") as fh:
                fh.write("It's a book by Eric Carle.\n")
            self.assertEqual(unbot.run_verify(p, q, unbot.Config())["facts"]["dropped"], [])


class TestVoice(unittest.TestCase):
    def test_profile(self):
        text = ("I think it's fine. I don't love it, but I'll ship it; we can fix it later. "
                "The colour is wrong. I've organised the files by date.") * 3
        p = unbot.voice_profile([("me.md", text)])
        self.assertEqual(p["person"], "I")
        self.assertEqual(p["spelling"], "UK")
        self.assertGreater(p["contractions_per_1k"], 50)
        self.assertGreater(p["semicolons_per_1k"], 0)

    def test_compare_flags_mismatches(self):
        sample = unbot.voice_profile([("s.md", "We ship small. We test it. It's quick. We like that. " * 10)])
        draft = unbot.voice_profile([("d.md", ("Furthermore, the organization has implemented a comprehensive set of initiatives "
                                                "designed to improve outcomes across every department. ") * 10)])
        rows = {r["trait"]: r["match"] for r in unbot.compare_voice(sample, draft)}
        self.assertFalse(rows["sentence_words_avg"])
        self.assertFalse(rows["contractions_per_1k"])

    def test_cli(self):
        sample = os.path.join(ROOT, "docs", "examples", "after.md")
        draft = os.path.join(ROOT, "docs", "examples", "before.md")
        code, out, _ = run_cli("voice", sample, "--against", draft)
        self.assertEqual(code, 0)
        self.assertIn("Voice match:", out)
        code, out, _ = run_cli("voice", sample, "--format", "json")
        self.assertIn("sentence_words_avg", json.loads(out)["sample"])


class TestPackage(unittest.TestCase):
    """Every place that names the version agrees, so a release never ships half-bumped."""

    def test_versions_match(self):
        v = unbot.VERSION
        for rel in (".claude-plugin/plugin.json", ".cursor-plugin/plugin.json"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["version"], v, rel)
        with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["plugins"][0]["version"], v)
        skill = slurp(os.path.join(ROOT, "skills", "unbot", "SKILL.md"))
        self.assertIn("version: %s" % v, skill)
        self.assertIn("aijacob/unbot@v%s" % v, skill)
        self.assertIn("aijacob/unbot@v%s" % v, slurp(os.path.join(ROOT, "README.md")))
        first = re.search(r"^## (\S+)", slurp(os.path.join(ROOT, "CHANGELOG.md")), re.M).group(1)
        self.assertEqual(first, v)

    def test_installed_guard_rules_do_not_fail_the_file(self):
        self.assertEqual(rules_in("# Project\n\nShort intro.\n\n" + unbot.GUARD_BLOCK + "\n"), set())

    def test_agent_manifests(self):
        y = slurp(os.path.join(ROOT, "skills", "unbot", "agents", "openai.yaml"))
        self.assertIn("display_name:", y)
        with open(os.path.join(ROOT, "package.json"), encoding="utf-8") as fh:
            pkg = json.load(fh)
        self.assertNotIn("version", pkg)
        for path in pkg["pi"]["skills"]:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, path, "SKILL.md")), path)


class TestConfigFiles(unittest.TestCase):
    """Config files found in the working folder must never crash unbot."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        with open(os.path.join(self.d, "a.md"), "w", encoding="utf-8") as fh:
            fh.write("We delve into it.\n")

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_in(self, *args, config=None, name="unbot.json"):
        if config is not None:
            with open(os.path.join(self.d, name), "w", encoding="utf-8") as fh:
                fh.write(config)
        p = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8",
                           cwd=self.d, env=dict(os.environ, NO_COLOR="1"))
        return p.returncode, p.stdout, p.stderr

    def test_empty_or_blank_config_means_defaults(self):
        for text in ("", "   \n\n", "﻿"):
            with self.subTest(text=repr(text)):
                code, out, err = self.run_in("audit", "a.md", "--format", "json", config=text)
                self.assertEqual(code, 0, err)
                self.assertNotIn("Traceback", err)
                self.assertEqual(json.loads(out)["findings"][0]["rule"], "VOC001")

    def test_report_redirected_into_unbot_json(self):
        # Like `unbot audit ... > unbot.json`: the empty file exists before unbot starts.
        with open(os.path.join(self.d, "unbot.json"), "w", encoding="utf-8") as fh:
            p = subprocess.run([sys.executable, SCRIPT, "audit", "a.md", "--format", "json"], stdout=fh,
                               stderr=subprocess.PIPE, text=True, cwd=self.d)
        self.assertEqual(p.returncode, 0, p.stderr)
        code, out, err = self.run_in("audit", "a.md", "--format", "json")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["summary"]["findings"], 1)

    def test_broken_config_is_a_clean_error(self):
        for text, msg in (("{bad", "not valid JSON (line 1, column 2"),
                          ("[1, 2]", "must hold a JSON object"),
                          ('{"disable": [1]}', '"disable" must be a list of strings'),
                          ('{"fail_under": "80"}', '"fail_under" must be a number'),
                          ('{"register": "chatty"}', '"register" must be')):
            with self.subTest(text=text):
                code, out, err = self.run_in("audit", "a.md", config=text)
                self.assertEqual(code, 2)
                self.assertIn(msg, err)
                self.assertNotIn("Traceback", err)

    def test_lenient_values(self):
        code, out, err = self.run_in("audit", "a.md", "--format", "json",
                                     config='﻿{"disable": "voc001", "extensions": ["md"]}')
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["findings"], [])
        code, out, err = self.run_in("audit", "a.md", config='{"disable": ["XYZ999"]}')
        self.assertIn("unknown rule XYZ999", err)

    def test_dot_config_comes_first(self):
        self.run_in("audit", "a.md", config="", name="unbot.json")
        code, out, err = self.run_in("audit", "a.md", "--format", "json", config='{"disable": ["VOC001"]}', name=".unbot.json")
        self.assertEqual(json.loads(out)["findings"], [])

    def test_explicit_config_paths(self):
        code, _, err = self.run_in("audit", "a.md", "--config", "nope.json")
        self.assertEqual(code, 2)
        self.assertIn("config not found", err)
        code, _, err = self.run_in("audit", "a.md", "--config", "empty.json", config="", name="empty.json")
        self.assertEqual(code, 0, err)


class FakeModel:
    """Stands in for a base model: returns scripted candidates in order."""

    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.prompts = []

    def complete(self, prompt, n, temperature, max_tokens, stop, seed=0):
        self.prompts.append(prompt)
        out, self.outputs = self.outputs[:n], self.outputs[n:]
        return out + [""] * (n - len(out))


class TestHumanize(unittest.TestCase):
    CFG = unbot.Config()

    def check(self, src, cand):
        return unbot.check_candidate(src, cand, set(), self.CFG)

    def test_protect_and_restore(self):
        text = "See [the docs](https://a.example/d) and run `make test` at https://b.example now."
        prot, saved = unbot._protect(text)
        self.assertEqual(prot, "See [[1]] and run [[2]] at [[3]] now.")
        self.assertEqual(unbot._restore(prot, saved), text)

    def test_candidate_rules(self):
        src = "Last spring Acme cut build times from 14 minutes to 6 for 1,200 teams."
        self.assertTrue(self.check(src, "Build times at Acme went from 14 minutes to 6 for 1,200 teams last spring.")[0])
        self.assertIn("dropped number", self.check(src, "Last spring Acme cut build times from 14 minutes for 1,200 teams.")[2])
        self.assertIn("added number", self.check(src, "Last spring Acme cut build times from 14 minutes to 6 for 1,200 teams in 2024.")[2])
        self.assertIn("dropped name", self.check(src, "Build times went from 14 minutes to 6 for 1,200 teams last spring.")[2])
        self.assertIn("added name", self.check(src, "Last spring Acme, backed by Google, cut build times from 14 to 6 minutes for 1,200 teams.")[2])
        self.assertIn("barely changed", self.check(src, src)[2])

    def test_rejects_drift_dashes_tells_and_lost_placeholders(self):
        src = "It reviews pull requests on [[1]] and suggests fixes you can apply in one click."
        self.assertIn("lost or repeated", self.check(src, "It reviews pull requests and suggests fixes you can apply in one click.")[2])
        self.assertIn("meaning drifted", self.check(src, "It reviews pull requests on [[1]], fixes typos, writes tests, and helps you deploy apps.")[2])
        self.assertIn("added a dash", self.check(src, "On [[1]] it reviews pull requests " + DASH + " and suggests one-click fixes.")[2])
        self.assertIn("added a tell", self.check(src, "It seamlessly reviews pull requests on [[1]] and suggests fixes you apply in one click.")[2])

    def test_negation_certainty_and_word_endings(self):
        src = "The importer does not delete old records, so a second run may create duplicates."
        self.assertIn("lost a negation", self.check(src, "The importer deletes old records, and running it a second time may create duplicates.")[2])
        self.assertIn("how certain", self.check(src, "Old records aren't deleted by the importer, so a second run creates duplicates.")[2])
        self.assertTrue(self.check(src, "A second run may create duplicates, since the importer doesn't delete old records.")[0])
        self.assertEqual(unbot._content_words("suggests fixes"), unbot._content_words("suggesting a fix"))
        self.assertEqual(unbot._content_words("trusted links"), unbot._content_words("trust the link"))

    def test_humanize_text_rewrites_and_keeps(self):
        text = ("# Title\n\nAcme cut build times from 14 minutes to 6 in March.\n\n"
                "```\nmake test\n```\n\nSee [the docs](https://a.example/docs) for setup steps on Linux.\n")
        model = FakeModel([
            "Acme cut build times to 6 minutes in March.",                      # dropped 14: rejected
            "In March Acme got build times down from 14 minutes to 6.",         # good
        ] + [""] * 4 + ["Setup steps for Linux are in [[1]]."] + [""] * 20)
        out, report = unbot.humanize_text(text, model, self.CFG, candidates=6)
        self.assertIn("In March Acme got build times down from 14 minutes to 6.", out)
        self.assertIn("Setup steps for Linux are in [the docs](https://a.example/docs).", out)
        self.assertIn("```\nmake test\n```", out)
        self.assertTrue(out.startswith("# Title\n\n"))
        self.assertEqual([r["status"] for r in report], ["rewritten", "rewritten"])
        self.assertIn("Rewrite:", model.prompts[0])
        self.assertNotIn("https://a.example", "".join(model.prompts))

    def test_options_are_collected_and_applied(self):
        text = "# T\n\nAcme cut build times from 14 minutes to 6 in March.\n\nLinks are in the first comment below this post.\n"
        good = ["In March Acme got build times down from 14 minutes to 6.", "Build times at Acme fell in March, 14 minutes to 6."]
        _, report = unbot.humanize_text(text, FakeModel(good + [""] * 60), self.CFG, candidates=2, want=4)
        self.assertEqual(sorted(report[0]["options"]), sorted(good))
        self.assertEqual(report[1]["options"], [])
        data = {"paragraphs": [dict(r, pick=1 if r["options"] else 0) for r in report]}
        data["paragraphs"][0]["pick"] = 2
        self.assertEqual(unbot.apply_options(text, data), text.replace(report[0]["before"], report[0]["options"][1]))
        data["paragraphs"][0]["pick"] = 3
        with self.assertRaises(unbot.HumanizeError):
            unbot.apply_options(text, data)
        with self.assertRaises(unbot.HumanizeError):
            unbot.apply_options("Something else.\n", data)

    def test_apply_from_the_command_line(self):
        d = tempfile.mkdtemp()
        try:
            f, o, out = (os.path.join(d, n) for n in ("a.md", "o.json", "out.md"))
            with open(f, "w", encoding="utf-8") as fh:
                fh.write("Acme cut build times from 14 minutes to 6.\n")
            with open(o, "w", encoding="utf-8") as fh:
                json.dump({"paragraphs": [{"before": "Acme cut build times from 14 minutes to 6.", "pick": 1,
                                           "options": ["Builds at Acme take 6 minutes, down from 14."]}]}, fh)
            code, _, err = run_cli("humanize", f, "--apply", o, "--out", out)
            self.assertEqual(code, 0, err)
            with open(out, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "Builds at Acme take 6 minutes, down from 14.\n")
            with open(o, "w", encoding="utf-8") as fh:
                fh.write("[]")
            self.assertEqual(run_cli("humanize", f, "--apply", o)[0], 2)
        finally:
            shutil.rmtree(d)

    def test_paragraph_kept_when_no_candidate_passes(self):
        text = "Acme cut build times from 14 minutes to 6 in March.\n"
        out, report = unbot.humanize_text(text, FakeModel([]), self.CFG, candidates=3)
        self.assertEqual(out, text)
        self.assertEqual(report[0]["status"], "kept")

    def test_list_items_keep_their_marker(self):
        text = "- Acme cut build times from 14 minutes to 6 in March.\n"
        out, _ = unbot.humanize_text(text, FakeModel(["In March Acme got build times down from 14 minutes to 6."]),
                                     self.CFG, candidates=1)
        self.assertEqual(out, "- In March Acme got build times down from 14 minutes to 6.\n")

    def test_keep_protects_lowercase_names(self):
        text = "The tool is unbot and it checks 3 kinds of writing for patterns.\n"
        cand = "This tool checks 3 kinds of writing and looks for the patterns in them."
        out, report = unbot.humanize_text(text, FakeModel([cand] * 3), self.CFG, candidates=1, keep=["unbot"])
        self.assertEqual(report[0]["status"], "kept")
        self.assertIn("dropped name unbot", report[0]["reason"])

    def test_author_sample_goes_into_the_prompt(self):
        model = FakeModel([])
        sample = "I ship small things and I write about them on weekends, mostly late at night with too much coffee."
        unbot.humanize_text("Acme cut build times from 14 minutes to 6 in March.\n", model, self.CFG, 1, sample_text=sample)
        self.assertIn("too much coffee", model.prompts[0])

    def test_run_check_reads_the_last_number(self):
        cmd = '%s -c "import sys; t=sys.stdin.read(); print(\'ai score:\', len(t))"' % sys.executable
        self.assertEqual(unbot.run_check(cmd, "abcd"), 4.0)
        with self.assertRaises(unbot.HumanizeError):
            unbot.run_check('%s -c "print(\'no score\')"' % sys.executable, "x")

    def test_cli_explains_a_missing_server(self):
        d = tempfile.mkdtemp()
        try:
            path = os.path.join(d, "a.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("Acme cut build times from 14 minutes to 6 in March.\n")
            code, out, err = run_cli("humanize", path, "--url", "http://127.0.0.1:9", "--quiet")
            self.assertEqual(code, 2)
            self.assertIn("can't reach", err)
            self.assertIn("ollama pull", err)
        finally:
            shutil.rmtree(d)


class TestOwnDocs(unittest.TestCase):
    """unbot's own prose must pass unbot."""

    def test_readme_and_docs_score_a(self):
        paths = [os.path.join(ROOT, p) for p in ("README.md", "CONTRIBUTING.md", "AGENTS.md", "CHANGELOG.md", "skills/unbot/SKILL.md")]
        r = unbot.run_audit(paths, unbot.Config())
        self.assertGreaterEqual(r["summary"]["score"], 90, unbot.render_text(r, unbot.Color(False)))

    def test_no_em_dashes_in_prose_files(self):
        for root, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in (".git", "fixtures", "examples", "__pycache__")]
            for fn in files:
                if fn.endswith((".md", ".yml", ".json", ".svg")):
                    with open(os.path.join(root, fn), encoding="utf-8") as fh:
                        self.assertNotIn(DASH, fh.read(), fn)


if __name__ == "__main__":
    unittest.main()
