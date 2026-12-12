"""Tests for the unbot GitHub App against a fake GitHub API. No network, no third-party packages."""
import base64
import hashlib
import hmac
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "app"))

import unbot_app  # noqa: E402

DASH = "\u2014"


# --------------------------------------------------------------------------
# A throwaway RSA key, made in pure Python so the tests need nothing installed
# --------------------------------------------------------------------------

def _probable_prime(bits, rnd):
    small = [3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47]
    while True:
        n = rnd.getrandbits(bits) | (1 << (bits - 1)) | (1 << (bits - 2)) | 1
        if any(n % p == 0 for p in small):
            continue
        d, r = n - 1, 0
        while d % 2 == 0:
            d //= 2
            r += 1
        for _ in range(24):
            a = rnd.randrange(2, n - 2)
            x = pow(a, d, n)
            if x in (1, n - 1):
                continue
            for _ in range(r - 1):
                x = pow(x, 2, n)
                if x == n - 1:
                    break
            else:
                break
        else:
            return n


def _der_len(n):
    if n < 0x80:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b


def _der_int(v):
    b = v.to_bytes((v.bit_length() + 8) // 8 or 1, "big")
    return b"\x02" + _der_len(len(b)) + b


def make_key(seed=7):
    rnd = random.Random(seed)
    e = 65537
    while True:
        p, q = _probable_prime(1024, rnd), _probable_prime(1024, rnd)
        phi = (p - 1) * (q - 1)
        if p != q and phi % e:
            break
    n, d = p * q, pow(e, -1, phi)
    parts = [0, n, e, d, p, q, d % (p - 1), d % (q - 1), pow(q, -1, p)]
    body = b"".join(_der_int(x) for x in parts)
    der = b"\x30" + _der_len(len(body)) + body
    b64 = base64.b64encode(der).decode()
    pem = "-----BEGIN RSA PRIVATE KEY-----\n%s\n-----END RSA PRIVATE KEY-----\n" % "\n".join(
        b64[i:i + 64] for i in range(0, len(b64), 64))
    return pem, n, e


PEM, N, E = make_key()


def verify_jwt(token):
    """Check an RS256 JWT with the public key, the way GitHub does."""
    head, body, sig = token.split(".")
    pad = lambda s: s + "=" * (-len(s) % 4)  # noqa: E731
    s = int.from_bytes(base64.urlsafe_b64decode(pad(sig)), "big")
    em = pow(s, E, N).to_bytes((N.bit_length() + 7) // 8, "big")
    digest = hashlib.sha256((head + "." + body).encode()).digest()
    assert em.startswith(b"\x00\x01\xff"), "bad padding"
    assert em.endswith(unbot_app._SHA256_INFO + digest), "bad digest"
    return json.loads(base64.urlsafe_b64decode(pad(body)))


# --------------------------------------------------------------------------
# Fake GitHub
# --------------------------------------------------------------------------

AI_POST = (
    "# Release notes\n"
    "\n"
    "It's worth noting that the new cache is much faster on cold starts.\n"
    "\n"
    "Teams can utilize the flag to warm the cache before a deploy.\n"
    "\n"
    "We fixed the importer. The parser now handles tabs.\n"
)

OLD_README = (
    "# Tool\n"
    "\n"
    "In today's fast-paced world, every team needs backups.\n"
    "\n"
    "Install it with pip.\n"
)
NEW_README = OLD_README.replace("Install it with pip.", "Install it with pip. We delve into the flags below.")


def patch_for_new(text):
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return "@@ -0,0 +1,%d @@\n" % len(lines) + "\n".join("+" + ln for ln in lines)


README_PATCH = (
    "@@ -3,3 +3,3 @@\n"
    " In today's fast-paced world, every team needs backups.\n"
    " \n"
    "-Install it with pip.\n"
    "+Install it with pip. We delve into the flags below."
)


class FakeGitHub:
    def __init__(self, files, pr_files, config=None):
        self.files = dict(files)
        if config is not None:
            self.files[".unbot.json"] = config
        self.pr_files = pr_files
        self.comments = []
        self.reviews = []
        self.checks = {}
        self.calls = []
        self.tokens = 0
        self.fail_review = False

    def __call__(self, method, url, headers, data):
        u = urllib.parse.urlparse(url)
        path, q = u.path, urllib.parse.parse_qs(u.query)
        body = json.loads(data) if data else None
        self.calls.append((method, path))
        auth = headers["Authorization"].split(" ", 1)[1]

        def ok(obj, status=200):
            return status, {}, json.dumps(obj).encode()

        if path == "/app/installations/99/access_tokens":
            claims = verify_jwt(auth)
            assert claims["iss"] == "4242"
            self.tokens += 1
            return ok({"token": "inst-token", "expires_at": "2099-01-01T00:00:00Z"}, 201)
        assert auth == "inst-token", "installation calls must use the installation token"
        if path == "/repos/o/r/pulls/7" and method == "GET":
            return ok(self.pr)
        if path.startswith("/repos/o/r/contents/"):
            name = urllib.parse.unquote(path[len("/repos/o/r/contents/"):])
            assert q["ref"] == [self.pr["head"]["sha"]]
            if name not in self.files:
                return 404, {}, b'{"message":"Not Found"}'
            return 200, {}, self.files[name].encode()
        if path == "/repos/o/r/pulls/7/files":
            return ok(self.pr_files)
        if path == "/repos/o/r/pulls/7/comments" and method == "GET":
            return ok(self.comments)
        if path == "/repos/o/r/pulls/7/comments" and method == "POST":
            self.comments.append(body)
            return ok({"id": len(self.comments)}, 201)
        if path == "/repos/o/r/check-runs" and method == "POST":
            cid = len(self.checks) + 1
            self.checks[cid] = {"create": body, "updates": []}
            return ok({"id": cid}, 201)
        if path.startswith("/repos/o/r/check-runs/") and method == "PATCH":
            self.checks[int(path.rsplit("/", 1)[1])]["updates"].append(body)
            return ok({})
        if path == "/repos/o/r/pulls/7/reviews" and method == "POST":
            if self.fail_review:
                return 422, {}, b'{"message":"Unprocessable"}'
            self.reviews.append(body)
            self.comments.extend(body["comments"])
            return ok({"id": len(self.reviews)})
        raise AssertionError("unexpected call %s %s" % (method, url))

    @property
    def pr(self):
        return {"number": 7, "state": "open", "head": {"sha": "abc123"}, "user": {"login": "someone", "type": "User"}}


def delivery(app, payload, event="pull_request", secret="shh"):
    body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return app.handle({"X-GitHub-Event": event, "X-Hub-Signature-256": sig}, body)


def pr_event(action="opened", login="someone"):
    return {"action": action, "installation": {"id": 99}, "repository": {"full_name": "o/r"},
            "pull_request": {"number": 7, "user": {"login": login, "type": "User"}}}


def standard_fake(config=None):
    return FakeGitHub(
        {"docs/notes.md": AI_POST, "README.md": NEW_README, "src/app.py": "print('hi')\n"},
        [{"filename": "docs/notes.md", "status": "added", "changes": 7, "patch": patch_for_new(AI_POST)},
         {"filename": "README.md", "status": "modified", "changes": 2, "patch": README_PATCH},
         {"filename": "src/app.py", "status": "added", "changes": 1, "patch": "@@ -0,0 +1 @@\n+print('hi')"},
         {"filename": "old.md", "status": "removed", "changes": 3}],
        config)


def make_app(fake):
    return unbot_app.App("4242", PEM, "shh", transport=fake)


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------

class Crypto(unittest.TestCase):
    def test_jwt_verifies_with_public_key(self):
        key = unbot_app.load_private_key(PEM)
        claims = verify_jwt(unbot_app.app_jwt("4242", key, now=1_700_000_000))
        self.assertEqual(claims, {"iat": 1_700_000_000 - 60, "exp": 1_700_000_000 + 540, "iss": "4242"})

    def test_key_from_env_forms(self):
        flat = PEM.strip().replace("\n", "\\n")
        b64 = base64.b64encode(PEM.encode()).decode()
        for form in (PEM, flat, b64):
            self.assertEqual(unbot_app.load_private_key(form)["n"], N)
        with self.assertRaises(ValueError):
            unbot_app.load_private_key("not a key")

    @unittest.skipUnless(shutil.which("openssl"), "openssl not installed")
    def test_openssl_agrees(self):
        key = unbot_app.load_private_key(PEM)
        msg = b"unbot signs this"
        with tempfile.TemporaryDirectory() as d:
            kp, sp, mp, pub = (os.path.join(d, x) for x in ("k.pem", "s.bin", "m.bin", "pub.pem"))
            for path, data in ((kp, PEM.encode()), (sp, unbot_app.rsa_sign(key, msg)), (mp, msg)):
                with open(path, "wb") as fh:
                    fh.write(data)
            subprocess.run(["openssl", "rsa", "-in", kp, "-pubout", "-out", pub], check=True, capture_output=True)
            r = subprocess.run(["openssl", "dgst", "-sha256", "-verify", pub, "-signature", sp, mp], capture_output=True, text=True)
            self.assertIn("Verified OK", r.stdout)
            # and a PKCS#8 copy of the same key loads too
            p8 = os.path.join(d, "k8.pem")
            subprocess.run(["openssl", "pkcs8", "-topk8", "-nocrypt", "-in", kp, "-out", p8], check=True, capture_output=True)
            with open(p8) as fh:
                self.assertEqual(unbot_app.load_private_key(fh.read())["d"], key["d"])

    def test_signature_check(self):
        body = b'{"a":1}'
        good = "sha256=" + hmac.new(b"s", body, hashlib.sha256).hexdigest()
        self.assertTrue(unbot_app.verify_signature("s", body, good))
        self.assertFalse(unbot_app.verify_signature("s", body + b" ", good))
        self.assertFalse(unbot_app.verify_signature("s", body, ""))
        self.assertFalse(unbot_app.verify_signature("", body, good))


class Diff(unittest.TestCase):
    def test_added_lines(self):
        self.assertEqual(unbot_app.added_lines(README_PATCH), {5})
        self.assertEqual(unbot_app.added_lines(patch_for_new("a\nb\nc\n")), {1, 2, 3})
        two_hunks = "@@ -1,2 +1,2 @@\n-x\n+y\n z\n@@ -10,1 +10,2 @@\n w\n+v\n\\ No newline at end of file"
        self.assertEqual(unbot_app.added_lines(two_hunks), {1, 11})
        self.assertEqual(unbot_app.added_lines(None), set())

    def test_wanted_mirrors_cli(self):
        cfg = unbot_app.unbot.Config({"exclude": ["CHANGELOG.md", "docs/legacy/*"]})
        self.assertTrue(unbot_app.wanted("README.md", cfg))
        self.assertTrue(unbot_app.wanted("docs/a/b.mdx", cfg))
        self.assertFalse(unbot_app.wanted("src/a.py", cfg))
        self.assertFalse(unbot_app.wanted("node_modules/x/README.md", cfg))
        self.assertFalse(unbot_app.wanted(".github/ISSUE_TEMPLATE/bug.md", cfg))
        self.assertFalse(unbot_app.wanted("CHANGELOG.md", cfg))
        self.assertFalse(unbot_app.wanted("docs/legacy/old.md", cfg))


class Webhooks(unittest.TestCase):
    def test_rejects_bad_signature(self):
        app = make_app(standard_fake())
        status, _, job = app.handle({"X-GitHub-Event": "ping", "X-Hub-Signature-256": "sha256=00"}, b"{}")
        self.assertEqual((status, job), (401, None))

    def test_ping_and_ignored_events(self):
        app = make_app(standard_fake())
        self.assertEqual(delivery(app, {"zen": "hi"}, "ping")[:2], (200, "pong"))
        self.assertIsNone(delivery(app, pr_event("closed"))[2])
        self.assertIsNone(delivery(app, pr_event(login="dependabot[bot]"))[2])
        self.assertIsNone(delivery(app, {"action": "created", "installation": {"id": 99}, "repository": {"full_name": "o/r"}}, "issues")[2])

    def test_full_review(self):
        fake = standard_fake()
        app = make_app(fake)
        status, msg, job = delivery(app, pr_event())
        self.assertEqual((status, msg), (202, "queued"))
        result = job()

        # the check: created in progress, completed with a score, annotations on changed lines only
        check = fake.checks[1]
        self.assertEqual(check["create"]["status"], "in_progress")
        self.assertEqual(check["create"]["head_sha"], "abc123")
        final = check["updates"][-1]
        self.assertEqual(final["status"], "completed")
        self.assertEqual(final["conclusion"], "neutral")  # findings, but no fail_under set
        notes = [a for u in check["updates"] for a in u["output"]["annotations"]]
        self.assertTrue(notes)
        rules_by_file = {(a["path"], a["title"].split(":")[0]) for a in notes}
        self.assertIn(("docs/notes.md", "unbot PHR002"), rules_by_file)
        self.assertIn(("README.md", "unbot VOC001"), rules_by_file)
        self.assertNotIn(("README.md", "unbot PHR003"), rules_by_file, "untouched old line must not be flagged")
        self.assertTrue(all(a["path"] != "src/app.py" for a in notes))
        summary = final["output"]["summary"]
        self.assertIn("| `docs/notes.md` |", summary)
        self.assertIn("fail_under", summary)

        # one review, inline comments with a working suggestion
        self.assertEqual(len(fake.reviews), 1)
        review = fake.reviews[0]
        self.assertEqual(review["event"], "COMMENT")
        self.assertEqual(review["commit_id"], "abc123")
        by_line = {(c["path"], c["line"]): c["body"] for c in review["comments"]}
        self.assertNotIn(("README.md", 3), by_line)
        self.assertIn(("README.md", 5), by_line)
        throat = by_line[("docs/notes.md", 3)]
        self.assertIn("```suggestion\nThe new cache is much faster on cold starts.\n```", throat)
        self.assertIn("unbot-disable-line PHR002", throat)
        self.assertIn("```suggestion\nTeams can use the flag to warm the cache before a deploy.\n```", by_line[("docs/notes.md", 5)])
        self.assertNotIn("suggestion", by_line[("README.md", 5)])  # "delve" has no safe auto-fix
        self.assertIn("Signature AI vocabulary: `delve`", by_line[("README.md", 5)])
        # the PR score sits between the file scores, never below all of them
        title = final["output"]["title"]
        self.assertTrue(67 <= int(title.split("/")[0]) <= 77, title)
        self.assertEqual(result["comments"], len(review["comments"]))
        self.assertEqual(fake.tokens, 1)

        # a second push with nothing new posts no second review, and the token is reused
        status, msg, job = delivery(app, pr_event("synchronize"))
        job()
        self.assertEqual(len(fake.reviews), 1)
        self.assertEqual(fake.checks[2]["updates"][-1]["conclusion"], "neutral")
        self.assertEqual(fake.tokens, 1)

    def test_fail_under_and_app_settings(self):
        cfg = json.dumps({"fail_under": 95, "app": {"suggestions": False, "max_comments": 1}})
        fake = standard_fake(cfg)
        delivery(make_app(fake), pr_event())[2]()
        self.assertEqual(fake.checks[1]["updates"][-1]["conclusion"], "failure")
        self.assertEqual(len(fake.reviews[0]["comments"]), 1)
        self.assertNotIn("```suggestion", fake.reviews[0]["comments"][0]["body"])
        self.assertIn("over the comment limit", fake.reviews[0]["body"])

    def test_comments_off(self):
        fake = standard_fake(json.dumps({"app": {"comments": False}}))
        delivery(make_app(fake), pr_event())[2]()
        self.assertEqual(fake.reviews, [])
        self.assertTrue(fake.checks[1]["updates"][-1]["output"]["annotations"])

    def test_broken_config_is_reported_not_fatal(self):
        fake = standard_fake("{not json")
        delivery(make_app(fake), pr_event())[2]()
        final = fake.checks[1]["updates"][-1]
        self.assertEqual(final["status"], "completed")
        self.assertIn("`.unbot.json` was ignored", final["output"]["summary"])

    def test_no_prose_changed(self):
        fake = FakeGitHub({"a.py": "x = 1\n"}, [{"filename": "a.py", "status": "modified", "changes": 1, "patch": "@@ -1 +1 @@\n-x\n+x = 1"}])
        result = delivery(make_app(fake), pr_event())[2]()
        self.assertEqual(result["files"], 0)
        self.assertEqual(fake.checks[1]["updates"][-1]["conclusion"], "success")
        self.assertEqual(fake.reviews, [])

    def test_review_422_falls_back_to_single_comments(self):
        fake = standard_fake()
        fake.fail_review = True
        result = delivery(make_app(fake), pr_event())[2]()
        self.assertGreater(result["comments"], 0)
        self.assertEqual(len(fake.comments), result["comments"])

    def test_errors_close_the_check(self):
        fake = standard_fake()
        original = fake.__call__

        def boom(method, url, headers, data):
            if "contents/docs/notes.md" in url:
                raise RuntimeError("network down")
            return original(method, url, headers, data)

        app = unbot_app.App("4242", PEM, "shh", transport=boom)
        job = delivery(app, pr_event())[2]
        with self.assertRaises(RuntimeError):
            job()
        final = fake.checks[1]["updates"][-1]
        self.assertEqual((final["status"], final["conclusion"]), ("completed", "neutral"))
        self.assertIn("network down", final["output"]["summary"])

    def test_rerequested_check(self):
        fake = standard_fake()
        app = make_app(fake)
        payload = {"action": "rerequested", "installation": {"id": 99}, "repository": {"full_name": "o/r"},
                   "check_run": {"name": "unbot", "app": {"id": 4242}, "pull_requests": [{"number": 7}]}}
        status, msg, job = delivery(app, payload, "check_run")
        self.assertEqual(msg, "queued")
        job()
        self.assertEqual(fake.checks[1]["updates"][-1]["status"], "completed")
        other = dict(payload, check_run=dict(payload["check_run"], app={"id": 1}))
        self.assertIsNone(delivery(app, other, "check_run")[2])


class Suggestions(unittest.TestCase):
    def test_dash_suggestion_and_crlf(self):
        doc = unbot_app.unbot.Doc("a.md", "The build is fast %s it caches every layer.\n" % DASH)
        cfg = unbot_app.unbot.Config()
        edits = unbot_app.unbot.plan_fixes(doc, cfg)
        fixed = unbot_app.line_suggestion(doc, 1, edits)
        self.assertIsNotNone(fixed)
        self.assertNotIn(DASH, fixed)
        self.assertEqual(fixed, "The build is fast: it caches every layer.")

    def test_no_suggestions_on_crlf_files(self):
        fake = standard_fake()
        fake.files["docs/notes.md"] = AI_POST.replace("\n", "\r\n")
        delivery(make_app(fake), pr_event())[2]()
        notes = [c["body"] for c in fake.reviews[0]["comments"] if c["path"] == "docs/notes.md"]
        self.assertTrue(notes)
        self.assertFalse(any("```suggestion" in b for b in notes))

    def test_fence_grows_for_backticks(self):
        self.assertEqual(unbot_app._fence("use ```code``` here"), "````")
        self.assertEqual(unbot_app._fence("plain"), "```")


class Server(unittest.TestCase):
    def test_http_server_roundtrip(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        fake = standard_fake()
        app = make_app(fake)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), unbot_app.make_handler(app))
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            base = "http://127.0.0.1:%d" % srv.server_address[1]
            with urllib.request.urlopen(base + "/healthz") as r:
                self.assertEqual(r.read().strip(), b"ok")
            body = json.dumps({"zen": "x"}).encode()
            sig = "sha256=" + hmac.new(b"shh", body, hashlib.sha256).hexdigest()
            req = urllib.request.Request(base + "/", data=body, method="POST",
                                         headers={"X-GitHub-Event": "ping", "X-Hub-Signature-256": sig})
            with urllib.request.urlopen(req) as r:
                self.assertEqual(r.read().strip(), b"pong")
        finally:
            srv.shutdown()

    def test_wsgi_entry(self):
        fake = standard_fake()
        unbot_app._wsgi_app = make_app(fake)
        try:
            body = json.dumps(pr_event()).encode()
            sig = "sha256=" + hmac.new(b"shh", body, hashlib.sha256).hexdigest()
            import io
            environ = {"REQUEST_METHOD": "POST", "CONTENT_LENGTH": str(len(body)), "wsgi.input": io.BytesIO(body),
                       "HTTP_X_GITHUB_EVENT": "pull_request", "HTTP_X_HUB_SIGNATURE_256": sig}
            seen = {}
            out = unbot_app.application(environ, lambda s, h: seen.setdefault("status", s))
            self.assertEqual(seen["status"], "202 Accepted")
            self.assertEqual(b"".join(out).strip(), b"queued")
            self.assertEqual(fake.checks[1]["updates"][-1]["status"], "completed")  # ran before responding
        finally:
            unbot_app._wsgi_app = None

    def test_wsgi_without_settings_explains(self):
        saved = {k: os.environ.pop(k) for k in list(os.environ) if k in (
            "UNBOT_APP_ID", "APP_ID", "UNBOT_WEBHOOK_SECRET", "WEBHOOK_SECRET", "UNBOT_PRIVATE_KEY", "PRIVATE_KEY",
            "UNBOT_PRIVATE_KEY_PATH", "PRIVATE_KEY_PATH")}
        unbot_app._wsgi_app = None
        try:
            seen = {}
            out = unbot_app.application({"REQUEST_METHOD": "GET"}, lambda s, h: seen.setdefault("status", s))
            self.assertTrue(seen["status"].startswith("500"))
            self.assertIn(b"not configured", b"".join(out))
        finally:
            os.environ.update(saved)
            unbot_app._wsgi_app = None

    def test_vercel_entry_exposes_wsgi_app(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("vercel_index", os.path.join(ROOT, "api", "index.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertIs(mod.app, unbot_app.application)

    def test_from_env_reports_missing(self):
        with self.assertRaises(SystemExit) as cm:
            unbot_app.App.from_env({})
        self.assertIn("UNBOT_APP_ID", str(cm.exception))
        app = unbot_app.App.from_env({"APP_ID": "1", "WEBHOOK_SECRET": "s", "PRIVATE_KEY": PEM})
        self.assertEqual(app.app_id, "1")


if __name__ == "__main__":
    unittest.main()
