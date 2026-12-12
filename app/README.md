# unbot GitHub App

The [unbot](../README.md) engine as a pull request reviewer. Install it on a repository and every pull request that changes Markdown, HTML or text gets three things:

- An unbot check with the score for the changed files, a per-file table and annotations on the changed lines.
- Review comments on the lines the pull request adds. Text nobody touched is scored but never commented on.
- A Commit suggestion button wherever unbot can fix the line itself: throat-clearing openers, wordy phrases, em dashes, chat citation junk, mixed quotes.

A second push only comments on new findings, so a long pull request doesn't fill up with repeats.

Dependabot and Renovate are skipped. Pull requests from AI coding agents are reviewed like anyone else's; that is where most bot prose comes from.

## How it compares to the GitHub Action

| | Action | App |
|---|---|---|
| Setup in each repo | A workflow file | One click to install |
| Runs on | Your Actions minutes | The app's server |
| Inline review comments | No, annotations only | Yes |
| One-click fixes | No | Yes, as suggestions |
| Fails the build below a score | `fail-under` input | `fail_under` in `.unbot.json` |
| Works on private repos | Yes | Yes, if you install it there |

Use the Action when you want everything inside your own CI. Use the app when you want reviews without touching workflows.

## Settings

The app reads the same `.unbot.json` as the CLI and the Action, from the pull request's own head commit, so a change to the settings applies to the pull request that makes it. The app adds one optional block:

```json
{
  "exclude": ["CHANGELOG.md"],
  "fail_under": 80,
  "app": {
    "comments": true,
    "suggestions": true,
    "max_comments": 20
  }
}
```

- `fail_under`: the check fails below this score. Without it the check reports neutral when it finds tells and never blocks a merge.
- `comments: false`: check and annotations only, no review comments.
- `suggestions: false`: comments without the Commit suggestion button.
- `max_comments`: inline comments per push, 0 to 100. The check lists everything past the limit.

Inline `<!-- unbot-disable-line RULE -->` comments and every other engine setting work as they do in the CLI.

## Run your own copy

The app is one Python file with no dependencies beyond the standard library. It imports the engine from `skills/unbot/scripts/unbot.py`, so it always runs the rules of the commit you deploy.

### 1. Register a GitHub App

Go to Settings > Developer settings > GitHub Apps > New GitHub App (or the same page under an organization) and fill in:

| Field | Value |
|---|---|
| Webhook URL | Where you will host it, for example `https://unbot.example.com/` |
| Webhook secret | A long random string. Keep a copy for step 2 |
| Repository permissions | Checks: read and write. Contents: read-only. Pull requests: read and write. Metadata: read-only |
| Subscribe to events | Pull request, Check run |

After saving, note the App ID and click **Generate a private key**. GitHub downloads a `.pem` file.

### 2. Configure

| Variable | What it holds |
|---|---|
| `UNBOT_APP_ID` | The App ID |
| `UNBOT_WEBHOOK_SECRET` | The webhook secret |
| `UNBOT_PRIVATE_KEY` | The contents of the `.pem` file. Newlines written as `\n`, or the whole file base64-encoded, both work |
| `UNBOT_PRIVATE_KEY_PATH` | Or a path to the `.pem` file instead |
| `PORT` | Port for the built-in server, default 3000 |

The Probot-style names `APP_ID`, `WEBHOOK_SECRET` and `PRIVATE_KEY` are read too.

### 3. Run it

On any machine with Python 3.10 or newer:

```bash
git clone https://github.com/aijacob/unbot && cd unbot
UNBOT_APP_ID=123456 UNBOT_WEBHOOK_SECRET=... UNBOT_PRIVATE_KEY_PATH=unbot.pem python3 app/unbot_app.py
```

With Docker, from the repo root:

```bash
docker build -f app/Dockerfile -t unbot-app .
docker run -p 3000:3000 -e UNBOT_APP_ID=123456 -e UNBOT_WEBHOOK_SECRET=... -e UNBOT_PRIVATE_KEY="$(cat unbot.pem)" unbot-app
```

The server answers webhooks at any path, returns `ok` at `/healthz`, and does the review in the background so GitHub gets its reply in milliseconds.

### Deploy on Vercel

The repo is ready for Vercel's free plan: `api/index.py` exposes the app and `vercel.json` gives it a 60 second limit.

1. Import your fork at [vercel.com/new](https://vercel.com/new). Leave the framework preset on Other and the build settings empty.
2. Add `UNBOT_APP_ID`, `UNBOT_WEBHOOK_SECRET` and `UNBOT_PRIVATE_KEY` under Settings > Environment Variables, then redeploy.
3. Set the GitHub App's webhook URL to `https://<your-project>.vercel.app/api`.

Opening that URL in a browser shows the app and engine versions, or a line naming any missing setting.

Serverless hosts that speak WSGI can call `app.unbot_app:application` (also exported as `app`). There the review runs before the response goes out, so give the function a 60 second limit. Most reviews take one or two seconds.

### 4. Install and test

Open the app's public page, click Install, pick a repository and open a pull request that edits a Markdown file. The Recent Deliveries tab in the app settings shows each webhook and the server's reply if something doesn't arrive.

## Privacy

The app reads the changed prose files and `.unbot.json` at the pull request's head commit, and nothing else. It stores nothing: no database, no logs of file contents. Installation tokens live in memory and expire within an hour.
