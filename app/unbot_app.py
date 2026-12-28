#!/usr/bin/env python3
"""unbot GitHub App: reviews pull requests for the tells of AI-generated writing.

Install the app on a repository and every pull request that touches Markdown,
HTML or text gets:

  * an "unbot" check with the score and annotations on the changed lines,
  * review comments on the lines the PR added, never on untouched text,
  * a one-click "Commit suggestion" wherever unbot can fix the line itself.

Repeat pushes only comment on new findings. Settings come from the repo's own
.unbot.json, the same file the CLI and the GitHub Action read.

One file, Python 3.10+, standard library only, like unbot itself.

    UNBOT_APP_ID=123 UNBOT_WEBHOOK_SECRET=... UNBOT_PRIVATE_KEY_PATH=app.pem \\
        python3 app/unbot_app.py            # listens on $PORT (default 3000)

https://github.com/aijacob/unbot  (Apache 2.0, Athul Iyju Jacob)
"""
from __future__ import annotations

import base64
import fnmatch
import hashlib
import hmac
import json
import os
import re
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(os.path.dirname(HERE), "skills", "unbot", "scripts")
if ENGINE not in sys.path:
    sys.path.insert(0, ENGINE)

import unbot  # noqa: E402  (the engine, one directory over)

APP_VERSION = "1.0.0"
CHECK_NAME = "unbot"
API_VERSION = "2022-11-28"
MARK_RX = re.compile(r"<!-- unbot-app:([0-9a-f]{16}) -->")
RULES_URL = unbot.HOMEPAGE + "/blob/main/skills/unbot/references/rules.md#"

MAX_FILES = 60            # text files audited per run
MAX_BYTES = 400_000       # skip anything bigger, it is not prose
MAX_ANNOTATIONS = 150     # GitHub takes 50 per request; we send up to three batches
DEFAULTS = {"comments": True, "suggestions": True, "max_comments": 20}

PR_ACTIONS = {"opened", "reopened", "synchronize", "ready_for_review"}
SKIP_AUTHORS = ("dependabot", "renovate")


def log(*parts):
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), *parts, flush=True)


# --------------------------------------------------------------------------
# RS256 JWT with the standard library only
# --------------------------------------------------------------------------

def _der_item(buf, i):
    tag = buf[i]
    n = buf[i + 1]
    i += 2
    if n & 0x80:
        k = n & 0x7F
        n = int.from_bytes(buf[i:i + k], "big")
        i += k
    return tag, buf[i:i + n], i + n


def _der_sequence(buf):
    tag, body, _ = _der_item(buf, 0)
    if tag != 0x30:
        raise ValueError("not a DER sequence")
    out, i = [], 0
    while i < len(body):
        t, v, i = _der_item(body, i)
        out.append((t, v))
    return out


def load_private_key(pem):
    """Read the .pem GitHub gives you (PKCS#1) or a PKCS#8 key. Escaped \\n from env vars is fine."""
    pem = pem.strip()
    if "\\n" in pem and "\n" not in pem:
        pem = pem.replace("\\n", "\n")
    m = re.search(r"-----BEGIN (RSA )?PRIVATE KEY-----(.+?)-----END (?:RSA )?PRIVATE KEY-----", pem, re.S)
    if not m:
        try:  # some hosts only take one-line values, so a base64-encoded .pem works too
            return load_private_key(base64.b64decode(pem).decode())
        except Exception:
            raise ValueError("UNBOT_PRIVATE_KEY is not a PEM private key") from None
    der = base64.b64decode("".join(m.group(2).split()))
    items = _der_sequence(der)
    if not m.group(1):  # PKCS#8 wraps the PKCS#1 key in an octet string
        items = _der_sequence(items[2][1])
    ints = [int.from_bytes(v, "big") for t, v in items if t == 0x02]
    if len(ints) < 9:
        raise ValueError("UNBOT_PRIVATE_KEY is not an RSA private key")
    _, n, e, d, p, q, dp, dq, qi = ints[:9]
    return {"n": n, "e": e, "d": d, "p": p, "q": q, "dp": dp, "dq": dq, "qi": qi}


_SHA256_INFO = bytes.fromhex("3031300d060960864801650304020105000420")


def rsa_sign(key, message):
    """RSASSA-PKCS1-v1_5 with SHA-256, the RS256 that GitHub App JWTs need."""
    k = (key["n"].bit_length() + 7) // 8
    t = _SHA256_INFO + hashlib.sha256(message).digest()
    em = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    m = int.from_bytes(em, "big")
    m1 = pow(m, key["dp"], key["p"])
    m2 = pow(m, key["dq"], key["q"])
    s = m2 + ((key["qi"] * (m1 - m2)) % key["p"]) * key["q"]
    return s.to_bytes(k, "big")


def _b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def app_jwt(app_id, key, now=None):
    now = int(now if now is not None else time.time())
    head = _b64url(b'{"alg":"RS256","typ":"JWT"}')
    body = _b64url(json.dumps({"iat": now - 60, "exp": now + 540, "iss": str(app_id)}, separators=(",", ":")).encode())
    signing = (head + "." + body).encode()
    return head + "." + body + "." + _b64url(rsa_sign(key, signing))


def verify_signature(secret, body, header):
    if not secret or not header or not header.startswith("sha256="):
        return False
    want = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(want, header[7:])


# --------------------------------------------------------------------------
# GitHub REST client
# --------------------------------------------------------------------------

class GitHubError(Exception):
    def __init__(self, status, method, url, detail):
        super().__init__("%s %s -> %s %s" % (method, url, status, detail[:300]))
        self.status = status


def urllib_transport(method, url, headers, data):
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


class GitHub:
    def __init__(self, token, api="https://api.github.com", transport=None):
        self.token = token
        self.api = api.rstrip("/")
        self.transport = transport or urllib_transport

    def call(self, method, path, body=None, accept="application/vnd.github+json", raw=False):
        url = path if path.startswith("http") else self.api + path
        headers = {"Authorization": "Bearer " + self.token, "Accept": accept,
                   "X-GitHub-Api-Version": API_VERSION, "User-Agent": "unbot-app/" + APP_VERSION}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        status, rh, payload = self.transport(method, url, headers, data)
        if status >= 400:
            raise GitHubError(status, method, path, payload.decode("utf-8", "replace") if payload else "")
        if raw:
            return payload, rh
        return (json.loads(payload) if payload else None), rh

    def get(self, path, **kw):
        return self.call("GET", path, **kw)[0]

    def post(self, path, body):
        return self.call("POST", path, body)[0]

    def patch(self, path, body):
        return self.call("PATCH", path, body)[0]

    def pages(self, path, limit=30):
        sep = "&" if "?" in path else "?"
        url = path + sep + "per_page=100"
        out = []
        for _ in range(limit):
            items, rh = self.call("GET", url)
            out.extend(items)
            nxt = re.search(r'<([^>]+)>;\s*rel="next"', rh.get("Link", "") or rh.get("link", ""))
            if not nxt:
                break
            url = nxt.group(1)
        return out

    def file(self, repo, path, ref):
        """Raw file text at a commit, or None when it does not exist."""
        quoted = urllib.parse.quote(path, safe="/")
        try:
            raw, _ = self.call("GET", "/repos/%s/contents/%s?ref=%s" % (repo, quoted, ref),
                               accept="application/vnd.github.raw+json", raw=True)
        except GitHubError as e:
            if e.status == 404:
                return None
            raise
        return raw.decode("utf-8", "replace")


class Credentials:
    """App id + key -> short-lived installation tokens, cached until near expiry."""

    def __init__(self, app_id, key, api="https://api.github.com", transport=None):
        self.app_id = app_id
        self.key = key
        self.api = api
        self.transport = transport
        self._cache = {}
        self._lock = threading.Lock()

    def client(self, installation_id):
        with self._lock:
            tok, exp = self._cache.get(installation_id, (None, 0))
            if not tok or exp - time.time() < 300:
                gh = GitHub(app_jwt(self.app_id, self.key), self.api, self.transport)
                res = gh.post("/app/installations/%s/access_tokens" % installation_id, {})
                tok = res["token"]
                exp = _parse_time(res.get("expires_at")) or time.time() + 3000
                self._cache[installation_id] = (tok, exp)
        return GitHub(tok, self.api, self.transport)


def _parse_time(s):
    if not s:
        return None
    try:
        return time.mktime(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
    except ValueError:
        return None


# --------------------------------------------------------------------------
# Diff helpers
# --------------------------------------------------------------------------

HUNK_RX = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def added_lines(patch):
    """Line numbers (new side) that the diff adds or changes."""
    out, n = set(), 0
    for row in (patch or "").split("\n"):
        m = HUNK_RX.match(row)
        if m:
            n = int(m.group(1))
        elif row.startswith("+"):
            out.add(n)
            n += 1
        elif row.startswith("-") or row.startswith("\\"):
            continue
        else:
            n += 1
    return out


def wanted(path, cfg):
    """Mirror the CLI's folder walk: right extension, no vendored or hidden folders, not excluded."""
    if not path.lower().endswith(cfg.extensions):
        return False
    parts = path.split("/")
    if any(p in unbot.DEFAULT_EXCLUDE_DIRS or p.startswith(".") for p in parts[:-1]):
        return False
    return not any(fnmatch.fnmatch(path, g) or fnmatch.fnmatch(parts[-1], g) for g in cfg.exclude)


def app_settings(data):
    s = dict(DEFAULTS)
    raw = data.get("app") if isinstance(data, dict) else None
    if isinstance(raw, dict):
        for k in ("comments", "suggestions"):
            if isinstance(raw.get(k), bool):
                s[k] = raw[k]
        mc = raw.get("max_comments")
        if isinstance(mc, int) and not isinstance(mc, bool) and 0 <= mc <= 100:
            s["max_comments"] = mc
    return s


def load_repo_config(gh, repo, ref):
    """(Config, app settings, problem or None) from the PR's own .unbot.json."""
    for name in unbot.CONFIG_NAMES:
        text = gh.file(repo, name, ref)
        if text is None:
            continue
        if not text.strip():
            return unbot.Config(), dict(DEFAULTS), None
        try:
            data = json.loads(text)
            if unbot._is_report(data):
                continue
            return unbot.Config(data), app_settings(data), None
        except (ValueError, unbot.ConfigError) as e:
            return unbot.Config(), dict(DEFAULTS), "`%s` was ignored: %s" % (name, e)
    return unbot.Config(), dict(DEFAULTS), None


def line_suggestion(doc, line, edits):
    """The fixed text of one line, when unbot's own fixes cover it. None otherwise."""
    start = 0 if line == 1 else doc.nl[line - 2] + 1
    end = doc.nl[line - 1] if line - 1 < len(doc.nl) else len(doc.text)
    mine = [ed for ed in edits if start <= ed[0] and ed[1] <= end and "\n" not in ed[2]]
    if not mine:
        return None
    original = doc.text[start:end]
    fixed = unbot.apply_edits(original, [(s - start, e - start, r, k) for s, e, r, k in mine])
    return fixed if fixed != original else None


def pr_summary(per_file, findings):
    """One score for the PR: the per-file scores, weighted by length. Short files no longer drag each other down."""
    weight = [max(p["words"], 50) for p in per_file]
    score = int(round(sum(p["score"] * w for p, w in zip(per_file, weight)) / sum(weight)))
    gated = any(unbot.RULES[f["rule"]][5] for f in findings)
    if gated:
        score = min(score, unbot.GATE_CAP)
    grade = unbot.grade_for(score)
    return {"score": score, "grade": grade, "verdict": unbot.VERDICT[grade], "gated": gated}


def _key(path, line_text, rules):
    return hashlib.sha256(("%s\n%s\n%s" % (path, line_text.strip(), ",".join(sorted(rules)))).encode()).hexdigest()[:16]


def _fence(text):
    return "````" if "```" in text else "```"


def comment_body(path, doc, line, findings, suggestion, key):
    parts = []
    for f in findings:
        cat, sev, scope, title, fix, gate, fixable = unbot.RULES[f["rule"]]
        found = re.sub(r"\s+", " ", f.get("match") or "").strip()
        lead = "**unbot** [`%s`](%s%s) %s" % (f["rule"], RULES_URL, f["rule"].lower(), title)
        if found and len(found) <= 80 and "`" not in found:
            lead += ": `%s`" % found
        parts.append(lead + "  \n" + fix)
    body = "\n\n".join(parts)
    if suggestion is not None:
        fence = _fence(suggestion)
        body += "\n\n%ssuggestion\n%s\n%s" % (fence, suggestion, fence)
    body += "\n\n<sub>Wrong call? Add `<!-- unbot-disable-line %s -->` to the line, or disable the rule in `.unbot.json`.</sub>" % (
        " ".join(sorted({f["rule"] for f in findings})))
    return body + "\n<!-- unbot-app:%s -->" % key


# --------------------------------------------------------------------------
# The review
# --------------------------------------------------------------------------

LEVEL = {"high": "warning", "medium": "warning", "low": "notice"}


def review_pull(gh, repo, pr, log=log):
    """Audit one pull request and report back. Returns a small dict for logs and tests."""
    number = pr["number"]
    head = pr["head"]["sha"]
    if pr.get("state") != "open":
        return {"skipped": "closed"}

    check = gh.post("/repos/%s/check-runs" % repo, {
        "name": CHECK_NAME, "head_sha": head, "status": "in_progress",
        "details_url": unbot.HOMEPAGE, "external_id": "pr-%d" % number})
    check_path = "/repos/%s/check-runs/%d" % (repo, check["id"])

    try:
        result = _review(gh, repo, pr, head, check_path)
    except Exception as e:  # the check never stays spinning
        log("error", repo, "#%d" % number, repr(e))
        traceback.print_exc()
        gh.patch(check_path, {"status": "completed", "conclusion": "neutral",
                              "output": {"title": "unbot could not finish",
                                         "summary": "unbot hit an error and skipped this run. Push again to retry.\n\n`%s`" % str(e)[:500]}})
        raise
    log("reviewed", repo, "#%d" % number, json.dumps(result))
    return result


def _review(gh, repo, pr, head, check_path):
    number = pr["number"]
    cfg, settings, problem = load_repo_config(gh, repo, head)
    files = [f for f in gh.pages("/repos/%s/pulls/%d/files" % (repo, number))
             if f.get("status") != "removed" and wanted(f["filename"], cfg)]
    skipped_big = 0
    docs, crlf = [], set()
    for f in files[:MAX_FILES]:
        if f.get("changes", 0) == 0 and f.get("status") != "renamed":
            continue
        text = gh.file(repo, f["filename"], head)
        if text is None:
            continue
        if len(text.encode("utf-8", "replace")) > MAX_BYTES:
            skipped_big += 1
            continue
        lines = added_lines(f.get("patch"))
        if not f.get("patch") and f.get("status") == "added":
            lines = set(range(1, text.count("\n") + 2))
        docs.append((f["filename"], text, lines))
        if "\r" in text:
            crlf.add(f["filename"])  # a suggestion would rewrite the line ending, so skip them here

    if not docs:
        gh.patch(check_path, {"status": "completed", "conclusion": "success",
                              "output": {"title": "No prose changed",
                                         "summary": "This pull request does not change Markdown, HTML or text files unbot checks." +
                                         ("\n\n" + problem if problem else "")}})
        return {"files": 0, "findings": 0, "comments": 0}

    all_findings, total_words, per_file, changed = [], 0, [], []
    for path, text, lines in docs:
        doc = unbot.Doc(path, text)
        fs = unbot.audit_doc(doc, cfg)
        sc = unbot.score_findings(fs, doc.words)
        for f in fs:
            f["path"] = path
        all_findings.extend(fs)
        total_words += doc.words
        mine = [f for f in fs if unbot.RULES[f["rule"]][2] == "hit" and f["line"] in lines]
        per_file.append({"path": path, "words": doc.words, "score": sc["score"], "grade": sc["grade"], "new": len(mine)})
        changed.extend((doc, f) for f in mine)

    summary = pr_summary(per_file, all_findings)
    fail_under = cfg.fail_under
    if fail_under and summary["score"] < fail_under:
        conclusion = "failure"
    elif changed:
        conclusion = "neutral" if not fail_under else "success"
    else:
        conclusion = "success"

    # inline review comments, grouped per line, skipping what earlier pushes already flagged
    posted = 0
    if settings["comments"] and settings["max_comments"] and changed:
        seen = set()
        for c in gh.pages("/repos/%s/pulls/%d/comments" % (repo, number)):
            for k in MARK_RX.findall(c.get("body") or ""):
                seen.add(k)
        by_line = {}
        for doc, f in changed:
            by_line.setdefault((doc.path, f["line"]), (doc, []))[1].append(f)
        ranked = sorted(by_line.items(), key=lambda kv: (min(unbot.SEV_ORDER[unbot.RULES[f["rule"]][1]] for f in kv[1][1]), kv[0]))
        comments, fresh, fixes = [], 0, {}
        for (path, line), (doc, fs) in ranked:
            uniq = []
            for f in sorted(fs, key=lambda f: unbot.SEV_ORDER[unbot.RULES[f["rule"]][1]]):
                if f["rule"] not in [u["rule"] for u in uniq]:
                    uniq.append(f)
            line_text = doc.text.split("\n")[line - 1] if line - 1 < len(doc.text.split("\n")) else ""
            key = _key(path, line_text, [f["rule"] for f in uniq])
            if key in seen:
                continue
            fresh += 1
            if len(comments) >= settings["max_comments"]:
                continue
            sug = None
            if settings["suggestions"] and path not in crlf:
                rules = {f["rule"] for f in uniq}
                if path not in fixes:
                    fixes[path] = unbot.plan_fixes(doc, cfg)
                edits = [ed for ed in fixes[path] if ed[3] in rules]
                sug = line_suggestion(doc, line, edits)
            comments.append({"path": path, "line": line, "side": "RIGHT",
                             "body": comment_body(path, doc, line, uniq, sug, key)})
        if comments:
            more = fresh - len(comments)
            body = "unbot found AI-writing tells on %d line%s this PR changes. Score for the changed files: **%d/100 (%s)**." % (
                len(comments), "" if len(comments) == 1 else "s", summary["score"], summary["grade"])
            if more > 0:
                body += " %d more line%s over the comment limit; the **unbot** check lists them." % (more, "" if more == 1 else "s")
            posted = _post_review(gh, repo, number, head, body, comments)

    # the check run: summary, per-file table, annotations on changed lines
    title = "%d/100 (%s) %s" % (summary["score"], summary["grade"], summary["verdict"])
    if changed:
        title += ", %d on changed lines" % len(changed)
    text = _check_summary(summary, per_file, changed, fail_under, problem, skipped_big, len(files) > MAX_FILES)
    annotations = []
    for doc, f in sorted(changed, key=lambda x: (unbot.SEV_ORDER[unbot.RULES[x[1]["rule"]][1]], x[0].path, x[1]["line"]))[:MAX_ANNOTATIONS]:
        cat, sev, scope, rtitle, fix, gate, fixable = unbot.RULES[f["rule"]]
        annotations.append({"path": doc.path, "start_line": f["line"], "end_line": f["line"],
                            "annotation_level": LEVEL[sev], "title": "unbot %s: %s" % (f["rule"], rtitle),
                            "message": "%s\n\n%s" % (f["excerpt"], fix)})
    batches = [annotations[i:i + 50] for i in range(0, len(annotations), 50)] or [[]]
    for i, batch in enumerate(batches):
        last = i == len(batches) - 1
        out = {"title": title[:250], "summary": text[:65000], "annotations": batch}
        body = {"output": out}
        if last:
            body.update({"status": "completed", "conclusion": conclusion})
        gh.patch(check_path, body)

    return {"files": len(docs), "score": summary["score"], "findings": len(changed), "comments": posted,
            "conclusion": conclusion}


def _post_review(gh, repo, number, head, body, comments):
    path = "/repos/%s/pulls/%d/reviews" % (repo, number)
    try:
        gh.post(path, {"commit_id": head, "event": "COMMENT", "body": body, "comments": comments})
        return len(comments)
    except GitHubError as e:
        if e.status != 422:
            raise
    # one bad line position sinks the whole review, so fall back to one comment at a time
    ok = 0
    for c in comments:
        try:
            gh.post("/repos/%s/pulls/%d/comments" % (repo, number), dict(c, commit_id=head))
            ok += 1
        except GitHubError as e:
            if e.status != 422:
                raise
    return ok


def _check_summary(summary, per_file, changed, fail_under, problem, skipped_big, truncated):
    s = summary
    words = sum(p["words"] for p in per_file)
    out = ["**%d/100 (%s)** %s across %d changed file%s, %s words." % (
        s["score"], s["grade"], s["verdict"], len(per_file), "" if len(per_file) == 1 else "s", format(words, ","))]
    if s["gated"]:
        out += ["", "> **Capped at %d.** Chatbot residue, citation artifacts or placeholders were found. Fix those first." % unbot.GATE_CAP]
    out.append("")
    out.append("%d finding%s on lines this pull request adds. Older text in these files counts toward the score but is not commented on." % (
        len(changed), "" if len(changed) == 1 else "s"))
    if fail_under:
        out += ["", "This repo fails the check below **%d** (`fail_under` in `.unbot.json`)." % fail_under]
    else:
        out += ["", "Set `\"fail_under\": 80` in `.unbot.json` to make this check fail below a score."]
    out += ["", "| File | Words | Score | New findings |", "|---|---:|---:|---:|"]
    for p in sorted(per_file, key=lambda x: x["score"]):
        out.append("| `%s` | %s | %d %s | %d |" % (p["path"], format(p["words"], ","), p["score"], p["grade"], p["new"]))
    if changed:
        groups = {}
        for doc, f in changed:
            groups.setdefault(f["rule"], []).append(f)
        out += ["", "### On changed lines", ""]
        for rule in sorted(groups, key=lambda r: (unbot.SEV_ORDER[unbot.RULES[r][1]], -len(groups[r]), r)):
            cat, sev, scope, title, fix, gate, fixable = unbot.RULES[rule]
            out.append("- **%s** `%s` %s (%d): %s" % (sev, rule, title, len(groups[rule]), fix))
    notes = []
    if problem:
        notes.append(problem)
    if skipped_big:
        notes.append("%d file%s over %d KB skipped." % (skipped_big, "" if skipped_big == 1 else "s", MAX_BYTES // 1000))
    if truncated:
        notes.append("Only the first %d prose files were checked." % MAX_FILES)
    if notes:
        out += [""] + ["> " + n for n in notes]
    out += ["", "<sub>[unbot](%s) %s, app %s. Run it locally: `python3 unbot.py audit <file>`</sub>" % (
        unbot.HOMEPAGE, unbot.VERSION, APP_VERSION)]
    return "\n".join(out)


# --------------------------------------------------------------------------
# Webhook dispatch
# --------------------------------------------------------------------------

class App:
    def __init__(self, app_id, private_key, webhook_secret, api="https://api.github.com", transport=None):
        self.app_id = str(app_id)
        self.secret = webhook_secret
        self.creds = Credentials(self.app_id, load_private_key(private_key), api, transport)
        self._locks = {}
        self._guard = threading.Lock()

    @classmethod
    def from_env(cls, env=None):
        env = os.environ if env is None else env
        app_id = env.get("UNBOT_APP_ID") or env.get("APP_ID")
        secret = env.get("UNBOT_WEBHOOK_SECRET") or env.get("WEBHOOK_SECRET")
        key = env.get("UNBOT_PRIVATE_KEY") or env.get("PRIVATE_KEY")
        key_path = env.get("UNBOT_PRIVATE_KEY_PATH") or env.get("PRIVATE_KEY_PATH")
        if not key and key_path:
            with open(key_path, encoding="utf-8") as fh:
                key = fh.read()
        missing = [n for n, v in (("UNBOT_APP_ID", app_id), ("UNBOT_WEBHOOK_SECRET", secret),
                                  ("UNBOT_PRIVATE_KEY or UNBOT_PRIVATE_KEY_PATH", key)) if not v]
        if missing:
            raise SystemExit("unbot app: set " + ", ".join(missing))
        return cls(app_id, key, secret, env.get("GITHUB_API_URL", "https://api.github.com"))

    def _lock(self, key):
        with self._guard:
            return self._locks.setdefault(key, threading.Lock())

    def handle(self, headers, body):
        """Verify and route one delivery. Returns (status, message, job or None); run job() to do the work."""
        h = {k.lower(): v for k, v in headers.items()}
        if not verify_signature(self.secret, body, h.get("x-hub-signature-256", "")):
            return 401, "bad signature", None
        event = h.get("x-github-event", "")
        try:
            payload = json.loads(body or b"{}")
        except ValueError:
            return 400, "bad json", None
        if event == "ping":
            return 200, "pong", None
        inst = (payload.get("installation") or {}).get("id")
        repo = (payload.get("repository") or {}).get("full_name")
        if not inst or not repo:
            return 202, "ignored", None

        if event == "pull_request" and payload.get("action") in PR_ACTIONS:
            pr = payload["pull_request"]
            login = ((pr.get("user") or {}).get("login") or "").lower()
            if login.startswith(SKIP_AUTHORS):  # dependency bumps; AI coding agents still get reviewed
                return 202, "ignored dependency bot", None
            return 202, "queued", lambda: self._run(inst, repo, pr["number"])

        if event == "check_run" and payload.get("action") == "rerequested":
            run = payload["check_run"]
            if str((run.get("app") or {}).get("id")) != self.app_id or run.get("name") != CHECK_NAME:
                return 202, "ignored", None
            prs = run.get("pull_requests") or []
            if not prs:
                return 202, "no pull request on this check", None
            return 202, "queued", lambda: self._run(inst, repo, prs[0]["number"])

        return 202, "ignored", None

    def _run(self, inst, repo, number):
        with self._lock((repo, number)):
            gh = self.creds.client(inst)
            # read the PR fresh: a newer push may have landed while this delivery waited
            pr = gh.get("/repos/%s/pulls/%d" % (repo, number))
            return review_pull(gh, repo, pr)


# --------------------------------------------------------------------------
# Servers: a long-running HTTP server, and a WSGI callable for serverless hosts
# --------------------------------------------------------------------------

INDEX = ("unbot GitHub App %s (engine %s) is running.\n"
         "Send GitHub webhooks here with POST. Source: %s\n")


def _run_job(job):
    try:
        job()
    except Exception:
        pass  # already logged and reported on the check


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        server_version = "unbot-app/" + APP_VERSION

        def _send(self, status, text):
            data = (text + "\n").encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path.split("?")[0] in ("/healthz", "/health"):
                return self._send(200, "ok")
            self._send(200, INDEX % (APP_VERSION, unbot.VERSION, unbot.HOMEPAGE))

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 25_000_000:
                return self._send(413, "too large")
            body = self.rfile.read(n)
            status, msg, job = app.handle(dict(self.headers.items()), body)
            self._send(status, msg)
            if job:
                threading.Thread(target=_run_job, args=(job,), daemon=True).start()

        def log_message(self, fmt, *args):
            log("http", fmt % args)

    return Handler


_wsgi_app = None


def application(environ, start_response):
    """WSGI entry (Vercel, gunicorn, any WSGI host). Work runs before the response, so set a 60 s limit."""
    global _wsgi_app
    if _wsgi_app is None:
        try:
            _wsgi_app = App.from_env()
        except (SystemExit, ValueError, OSError) as e:  # missing or broken settings: say so, don't crash
            start_response("500 Internal Server Error", [("Content-Type", "text/plain; charset=utf-8")])
            return [("unbot app is not configured: %s\n" % e).encode()]
    if environ.get("REQUEST_METHOD") != "POST":
        start_response("200 OK", [("Content-Type", "text/plain; charset=utf-8")])
        return [(INDEX % (APP_VERSION, unbot.VERSION, unbot.HOMEPAGE)).encode()]
    n = int(environ.get("CONTENT_LENGTH") or 0)
    body = environ["wsgi.input"].read(n) if n else b""
    headers = {k[5:].replace("_", "-"): v for k, v in environ.items() if k.startswith("HTTP_")}
    status, msg, job = _wsgi_app.handle(headers, body)
    if job:
        _run_job(job)
    reason = {200: "OK", 202: "Accepted", 400: "Bad Request", 401: "Unauthorized"}.get(status, "OK")
    start_response("%d %s" % (status, reason), [("Content-Type", "text/plain; charset=utf-8")])
    return [(msg + "\n").encode()]


app = application  # Vercel looks for `app`


def main():
    application_ = App.from_env()
    port = int(os.environ.get("PORT", "3000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(application_))
    log("unbot app %s (engine %s) listening on :%d" % (APP_VERSION, unbot.VERSION, port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
