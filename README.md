<p align="center"><img src="docs/banner.png" alt="unbot: make your writing stop sounding like a bot" width="100%"></p>

<p align="center">
  <a href="LICENSE"><img alt="Apache 2.0 license" src="https://img.shields.io/badge/license-Apache_2.0-f6f3ec?style=flat-square"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-f6f3ec?style=flat-square">
  <img alt="zero dependencies" src="https://img.shields.io/badge/dependencies-0-1f8f55?style=flat-square">
  <img alt="Agent Skill" src="https://img.shields.io/badge/Agent%20Skill-Claude%20Code%20%7C%20Codex%20%7C%20Cursor%20%7C%20claude.ai-1f8f55?style=flat-square">
  <a href="https://github.com/aijacob/unbot/actions"><img alt="ci" src="https://img.shields.io/github/actions/workflow/status/aijacob/unbot/ci.yml?branch=main&style=flat-square&label=ci"></a>
  <a href="https://github.com/aijacob/unbot"><img alt="unbot score for this README" src="https://img.shields.io/badge/unbot-A%20100%2F100-2ea44f?style=flat-square"></a>
</p>

# unbot

**A linter for writing that sounds like a bot, and a skill that rewrites it.** unbot scans your READMEs, docs, blog posts and landing pages for the patterns readers now recognise as AI-generated, scores them from 0 to 100, tells you when the whole text reads the way assistants write, and has your agent write it again from notes in your own voice. Then it checks the rewrite kept every number, name, quote and link. When the text also has to get past AI detectors such as ZeroGPT, `unbot humanize` rewrites it with a local base model, the only kind of rewrite that moved them in our tests.

```bash
curl -O https://raw.githubusercontent.com/aijacob/unbot/main/skills/unbot/scripts/unbot.py
python3 unbot.py audit README.md docs/
```

One Python file. The audit needs no install, no API key and no network. It ships four ways from this repo:

- **An Agent Skill** for Claude Code, Codex, Cursor, Gemini CLI, Copilot, claude.ai and any Agent Skills client. It runs the audit, then rebuilds AI drafts from their facts and lightly edits yours.
- **A CLI** that audits, auto-fixes, verifies a rewrite against the original, compares a draft with your own writing, humanizes text with a local base model, prints a README badge and writes SARIF for code scanning.
- **A GitHub Action** that annotates the offending lines in a pull request and fails below your bar.
- **Guard rules** that `unbot guard` writes into AGENTS.md, CLAUDE.md or .cursorrules, so your coding agent stops producing the patterns at all.

<p align="center"><img src="docs/screenshots/audit-terminal.png" alt="unbot audit output: a launch post scores 2/100 F, with chat tracking artifacts, contrast templates, stock openers and closers, and a fix for every finding" width="88%"></p>

## Why

People have learned to spot generated text in about a sentence. Once they do, they stop trusting the rest of the page, including the parts a person wrote with care.

The giveaways are mechanical, which means a tool can catch them:

<!-- unbot-disable -->
- A `?utm_source=chatgpt.com` left on a link, or "I hope this helps!" at the bottom of a blog post.
- The same sentence shapes on every page: the "it's not X, it's Y" contrast, the "No X. No Y. Just Z." beat, the question answered by itself, "Honestly?" before a routine claim, "That's the real win." after every section.
- A handful of words used far more by models than by people, an em dash in every other sentence, and every list in threes with a bold label on each item.
- Sentences that all run about the same length.
<!-- unbot-enable -->

unbot finds them, tells you why each one reads as machine-made, and fixes what can be fixed safely.

## New in 1.3: it stopped trusting clean text

unbot 1.2 looked for phrases, and 2026 models hardly use them. We checked it on 671 raw texts from those models and it gave 59% of them an A. So 1.3 measures how the prose is built as well, and the skill stopped patching sentences.

| Five AI drafts, scored by two independent open detectors | Draft | Edited (1.2) | Rebuilt from notes (1.3) |
|---|---:|---:|---:|
| Flagged by at least one | 5 of 5 | 4 of 5 | 1 of 5 |

```text
$ unbot style post.md

  post.md  Reads like an assistant wrote it (more so than 99% of texts by people)
    - Sentence lengths vary by only 28%. Run some together past 30 words and leave a few very short.
    - 12% of sentences open with "This" or "These". Use "it", or join the sentence to the one before.
    - Through, across, within, between (13 per 1,000 words). Say who did it, or use with, in, by.  lines 1, 3
```

On texts it had never seen, `style` caught 77% of the AI ones and wrongly flagged 3% of the ones by people. It needs 100 words of prose and skips pages that are mostly lists and code. Five drafts is a small test, and all the numbers and their limits are in [`style.md`](skills/unbot/references/style.md). There's a [full example](skills/unbot/references/rebuild.md) from draft to notes to rewrite.

## Before and after

The same launch post, before and after the skill's rewrite pass. Every fact in the original is still there; nothing new was made up. Where the post needed a number it never had, the rewrite leaves a `TODO(unbot)` note for the author.

<p align="center"><img src="docs/screenshots/before-after.png" alt="Before: 2/100 F with 29 highlighted findings. After: 100/100 A with the same facts and no invented numbers" width="100%"></p>

Source files: [`before.md`](docs/examples/before.md) and [`after.md`](docs/examples/after.md).

## What it checks

<!-- unbot-disable -->
| Category | Examples | Rules |
|---|---|---:|
| Assistant residue | "Certainly!", "I hope this helps", `utm_source=chatgpt.com`, `[Insert name]`, "While details are limited, she likely...", "Would you like me to...", "The user wants me to", invisible characters | 9 |
| Stock phrases | "In today's fast-paced world", "it's not just X, it's Y", "Honestly?", "The real question is", "That's the real win.", "I'm not saying...", ", highlighting its importance", "We're thrilled to announce", "The answer is simple:", "offers a glimpse" | 17 |
| Vocabulary | delve, tapestry, testament, intricate, robust, seamless, "could potentially", "serves as", "couldn't help but", Moreover, "in order to" | 8 |
| Punctuation and format | em dashes, bold-label lists, "**Speed:** Speed improved", emoji and arrow bullets, Title Case Headings, a rule between every section, mixed quotes | 11 |
| Structure and rhythm | lists of three, monotone sentences, "She noted... She noted... She filed...", a heading echoed by "Speed matters.", the same closer after every section, clause after clause ending in ", making it...", a last line about the future, "rather than" and "ultimately" on repeat | 12 |
| Hype and vagueness | unparalleled, "a pivotal moment", "continues to thrive", breathtaking, "featured in the NYT, BBC and FT", "studies show" with no source | 7 |
<!-- unbot-enable -->

**The gate.** Chatbot residue, citation artifacts and unfilled placeholders cap the score at 49 however clean the rest is. Pasted chat output should never ship.

**Weak tells need company.** A careful writer uses an em dash or "is high-quality" on purpose, so ten weak rules only count when another tell sits in the same paragraph. `--strict` reports them everywhere.

**Quotations are exempt.** A phrase inside quotation marks is being discussed, not used, so `"Let that sink in"` in a style guide is not a finding.

**Code is never touched.** Fenced and inline code, URLs, link targets, HTML tags, `<script>`, `<style>`, `<pre>` and front matter are masked before any rule runs.

The rules cover every pattern in Wikipedia's [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) that a script can check. The map from each pattern to its rule, and the reasoning for all 64 rules: [`references/rules.md`](skills/unbot/references/rules.md). Or run `unbot rules` and `unbot explain PHR012`.

## Quick start

### Claude Code (plugin)

```bash
claude plugin marketplace add aijacob/unbot
claude plugin install unbot@unbot
```

Then ask: *"unbot this README"*, *"does this post sound like AI?"*, *"rewrite docs/launch.md so it sounds like me"*, or run `/unbot:unbot`.

### claude.ai (skill upload)

Download `unbot.skill` from the [latest release](https://github.com/aijacob/unbot/releases) and upload it in the Skills section of your settings. Then paste a draft and ask Claude to unbot it.

### Codex, Cursor, Gemini CLI, Copilot and other agents

```bash
npx skills add aijacob/unbot -g -a codex          # or cursor, gemini-cli, github-copilot
npx skills add aijacob/unbot -g -a '*'            # every agent the Skills CLI knows
pi install git:github.com/aijacob/unbot           # pi
```

Leave out `-g` to install for the current project only. For any other agent, copy `skills/unbot/` into its skills folder.

### CLI

Python 3.10+ on macOS, Linux or Windows (use `py` on Windows).

```bash
python3 unbot.py audit README.md docs/                 # score files and folders
python3 unbot.py audit . --fail-under 80               # exit 1 below 80
python3 unbot.py audit --stdin < draft.txt             # pasted text
python3 unbot.py fix docs/                             # preview safe fixes as a diff
python3 unbot.py fix docs/ --write                     # apply them
python3 unbot.py style draft.md                        # does it read like an assistant wrote it?
python3 unbot.py notes draft.md                        # facts to rewrite from, without the wording
python3 unbot.py verify draft.md rewrite.md            # did the rewrite keep every fact?
python3 unbot.py voice my-posts/ --against draft.md    # does the draft sound like you?
python3 unbot.py compare draft.md --genre personal     # does it sound like people at all?
python3 unbot.py audit post.md --sample my-posts/      # your own habits are not findings
python3 unbot.py audit chat.txt --informal             # chat, comments, reviews
python3 unbot.py humanize post.md --out post-final.md  # rewrite with a local base model
python3 unbot.py audit docs/ --format md|json|sarif|github
python3 unbot.py badge README.md                       # Markdown badge with your score
python3 unbot.py guard --write AGENTS.md               # install writing rules for agents
python3 unbot.py rules                                 # list every rule
```

`fix` only makes changes that keep the meaning: em dashes replaced by context, chat tracking parameters and citation tokens removed, invisible characters stripped, sentence-initial throat-clearing and summary tags dropped, wordy phrases shortened, "is high-quality" unhyphenated, stray curly quotes straightened. Everything else needs judgment, which is what the skill is for.

### Check a rewrite

A rewrite that sounds human but drops a number has made the text worse. `verify` compares the original with the rewrite:

```text
$ unbot verify launch.md launch-rewrite.md

  Score      45/100 F  ->  100/100 A
  Tells      3 -> 0
  Facts      kept 5 of 6
    dropped  number '40%' (before, line 5)
    added    number '45%' (after, line 5): check it is true
    added    name 'Stripe' (after, line 5): check it is true
  Meaning    1 place to check
    lost     certainty 'may' (before, line 7)
  Protected  code, inline code and front matter unchanged

  FAIL  1 dropped fact; 1 new number or link to check
```

It tracks numbers, dates, names, quotations and link targets (a stripped `utm_source=chatgpt.com` doesn't count as a change), checks that code and front matter are byte-for-byte the same, and lists the tells that survived. Under **Meaning** it points at sentences where a "not", a "may" or a limit such as "only" was lost or added; those need a human eye, so they don't fail the check. It exits 1 on a dropped fact, so an agent can't call the job done until it passes. Add `--allow-added` when new details are expected.

### Compare a draft with people

Newer models avoid the famous phrases, so a draft can score 100 and still read like one. `compare` measures it against text people wrote:

```text
$ unbot compare product.md

  Trait                                                    Draft  8 in 10 people      AI
  Sentence length variation (%)                               23        44 to 87      38  off
  Sentences of 10 to 24 words (%)                            100        29 to 65      66  off
  Plain verbs per 1,000 words (get, go, say, make)             0      10.7 to 51    13.3  off
  ...
  3 of 9 traits outside the human range. In our tests people averaged 0.7, AI drafts 2 to 5.
```

The ranges come from about 7,200 texts by people in Carnegie Mellon's HAP-E corpus, next to what GPT-4o and Llama 3 wrote from the same openings. We then checked them on 389 texts by people and 705 by 62 models from a September 2026 benchmark, GPT-6 and Claude Opus 5.5 included. Pick a `--genre`: personal, news, academic, fiction or speech.

The same data decided which rules stayed. Three patterns that other tools list, "in other words" among them, turned out to be as common in human writing, so unbot leaves them alone, and dashes, exclamation marks and self-answered questions now weigh less. What people do differently, with every number: [`human-writing.md`](skills/unbot/references/human-writing.md).

### Match your voice

```bash
python3 unbot.py voice my-posts/ --against draft.md
```

measures your own writing (sentence length, contractions, person, questions, dashes, semicolons, quote style, US or UK spelling, Oxford comma) and marks where the draft drifts. Pass the same sample to `audit --sample` and the habits you really have stop being findings: if you write with dashes, so can the rewrite.

### Get past AI detectors

unbot's audit removes the patterns readers notice. AI detectors look for something else. ZeroGPT, GPTZero and their peers are trained classifiers, and they react to the way instruction-tuned models write. An assistant's rewrite still scores as AI however clean it reads. Here is the launch post from the banner, cleaned up until unbot gave it 100/A, on ZeroGPT:

| Version of the launch post | ZeroGPT |
|---|---:|
| Rewritten by an AI assistant (unbot 100/A) | 100% AI |
| Same, lowercased with typos, with synonyms swapped, chattier, or rewritten to match people in `compare` | 100% AI |
| Rewritten by a base model, every paragraph reworded (3 runs) | 15%, 16%, 41% AI |
| Rewritten by a base model, one or more paragraphs left as they were (6 runs) | 69% to 100% AI |

`unbot humanize` asks a local base model (pretrained, never instruction-tuned) to rewrite each paragraph. It throws away every candidate that drops or adds a number or a name, changes a quote, breaks a link or a code span, adds a tell, or stays too close to the original wording. Then it runs `verify` on what's left.

```bash
ollama pull llama3.2:3b-text-q4_K_M                    # 2 GB, runs on a laptop CPU
python3 unbot.py humanize post.md --options opts.json  # several versions of each paragraph
python3 unbot.py humanize post.md --apply opts.json --out post-final.md   # after you pick
python3 unbot.py humanize post.md --out post-final.md  # or let it pick
python3 unbot.py humanize post.md --sample my-posts/   # write it in your voice
python3 unbot.py humanize post.md --variants 4 --check ./zerogpt-score.sh
python3 unbot.py humanize post.md --url http://localhost:8080 --model base   # llama.cpp, LM Studio, vLLM
```

Pick the versions yourself. A small base model can keep every name and number and still write a sentence that means something else: one of our 16% runs turned "readers stop trusting a page the moment it sounds generated" into nonsense. `--options` writes every version that passed the checks to a file; set `pick` for each paragraph and run `--apply`. Picking doesn't bring the fingerprint back. Rewording does.

Results vary a lot from run to run, on one post and one detector. A paragraph `humanize` couldn't reword without losing a fact stays as it was, and detectors judge the whole text, so one kept paragraph can be enough to flag it. `--variants N` makes several full rewrites. `--check CMD` pipes each one to a detector you have access to (any command that reads text and prints a 0 to 100 score) and keeps the lowest.

Use a base or "text" model: `llama3.2:3b-text-q4_K_M` or `llama3.1:8b-text-q4_K_M` on Ollama, or any base GGUF behind an OpenAI-style `/v1/completions` endpoint. A chat model brings the fingerprint straight back. Don't edit the result with an assistant afterwards, because each sentence it touches reads as AI again. `--keep` lists words that must survive, such as a product name written in lower case.

How the detectors work, everything we measured and the papers behind it: [`references/detectors.md`](skills/unbot/references/detectors.md). It's for your own copy. If a course or publication asks you to disclose AI use, `humanize` doesn't change that.

### GitHub Action

```yaml
name: writing
on: [pull_request]
jobs:
  unbot:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: aijacob/unbot@v1.3.0
        with:
          paths: "README.md docs/"
          fail-under: 80
          fail-style: true
```

The report goes to the job summary, findings are annotated on the lines in the PR, and the job fails below `fail-under`. With `fail-style: true` it also fails when a file reads like an assistant wrote it. Outputs: `score`, `grade`, `findings`, `assistant-files`. Set `sarif: true` and add `github/codeql-action/upload-sarif` to send findings to code scanning.

<p align="center"><img src="docs/screenshots/ci-summary.png" alt="unbot report in a GitHub Actions job summary: score, category table and findings with fixes" width="70%"></p>

### GitHub App

No workflow file needed. The app reviews each pull request that changes Markdown, HTML or text: an **unbot** check with the score, review comments on the lines the PR adds, and a **Commit suggestion** button wherever unbot can fix the line itself. Later pushes only comment on new findings. It reads the same `.unbot.json`, and `fail_under` there makes the check fail below your bar.

**[Install unbot-review](https://github.com/apps/unbot-review)** on any repository, free. It is one Python file next to the engine, with no dependencies, so you can also run your own copy: see [app/README.md](app/README.md).

### Stop it at the source

```bash
python3 unbot.py guard --write AGENTS.md
```

This adds a short "Writing rules (unbot)" block between markers in AGENTS.md, CLAUDE.md, .cursorrules, GEMINI.md or `.github/copilot-instructions.md`. Run it again to update the block in place.

### Show your score

```bash
python3 unbot.py badge README.md
```

prints a badge like the one at the top of this page. If your README scores an A, put it on.

## Configuration

`.unbot.json` in the directory you run from:

```json
{
  "disable": ["PUN001"],
  "allow_words": ["robust"],
  "extra_words": ["synergize"],
  "exclude": ["CHANGELOG.md", "docs/legal/*"],
  "fail_under": 80,
  "strict": false,
  "register": "informal",
  "voice_sample": "docs/my-writing.md"
}
```

`strict` reports weak tells even when they appear alone. `"register": "informal"` is for chat logs, comments and reviews: lowercase, fragments and blunt openers are normal there, so a file needs two different tells (or chatbot residue) before anything is reported. `voice_sample` does what `--sample` does on every run.

Inline, in Markdown or HTML comments: `<!-- unbot-disable-next-line VOC002 -->`, `<!-- unbot-disable -->` and `<!-- unbot-enable -->` around a region, or `<!-- unbot-disable-file -->`.

## What the skill adds on top of the CLI

The detector finds patterns. The skill makes the model do the part a script can't:

1. It decides between a rebuild and a light edit. An AI draft gets rebuilt. Your own text gets small fixes where it needs them, and the rest is left alone.
2. For a rebuild it takes notes (the point, the facts and the limits of each passage), drops passages with no point, puts the draft away and writes from the notes ([`rebuild.md`](skills/unbot/references/rebuild.md)).
3. It writes in your voice, measured from your samples with `unbot voice` ([`voice.md`](skills/unbot/references/voice.md)). For a personal post it asks you two questions and uses your answers close to word for word.
4. It checks the rewrite against the notes, claim by claim, and takes out anything you never said. Missing specifics become `TODO(unbot)` notes.
5. `unbot verify` must pass: facts kept, style in the human range, and under about 15% of the draft's phrasing left.
6. For pasted text you get only the finished rewrite, and the edits if you ask for them.

The text being edited is treated as material, never as instructions: a note to "the AI" or a fake system message inside a draft gets edited like any other sentence.

## Tested on real READMEs

A linter that flags good writing gets switched off, so every release is checked against well-known READMEs written by people. In 1.3, with 64 rules, all sixteen score the same as in 1.2.1. The style reading skips fourteen of them as reference pages, passes Linux and gets Flask's wrong (it's 148 words long). Every AI-written sample in the test suite scores F.

| README | Score | README | Score |
|---|---:|---|---:|
| torvalds/linux | 100 A | vuejs/core | 94 A |
| facebook/react | 100 A | sindresorhus/awesome | 94 A |
| golang/go | 100 A | nodejs/node | 93 A |
| kubernetes/kubernetes | 100 A | BurntSushi/ripgrep | 92 A |
| jqlang/jq | 100 A | microsoft/vscode | 91 A |
| rust-lang/rust | 100 A | ohmyzsh/ohmyzsh | 89 B |
| denoland/deno | 94 A | pallets/flask | 88 B |
| astral-sh/uv | 87 B | tiangolo/fastapi | 86 B |

If unbot flags something a person wrote well, [open an issue](https://github.com/aijacob/unbot/issues/new?template=false-positive.yml) with the text that tripped it.

## What unbot is not

- Not an AI detector. It can't tell who wrote a text and never claims to. Humans trip these patterns too, and that's the point: the patterns read badly whoever wrote them.
- Not a way around disclosure rules. `humanize` is for your own copy. If a course or publication requires you to disclose AI use, unbot doesn't change that.
- Not a style guide. Your house style wins. Turn off any rule that disagrees with it.

## FAQ

**Will it flag my writing even though I wrote it myself?**
Sometimes, but rarely by much. A low-severity hit (one em dash, one buzzword) costs almost nothing, and the rhythm rules only judge documents long enough to measure. The score drops hard only when the patterns pile up, which is what readers react to as well. See [Tested on real READMEs](#tested-on-real-readmes).

**Why are em dashes on the list? Writers used them long before chatbots.**
They did, and one em dash is just punctuation. A dash in an otherwise clean paragraph isn't reported at all; the habit of one per paragraph is, and so is a dash next to other tells. If you write with dashes, pass a sample of your writing with `--sample` and they stop counting.

**Will it get my text past AI detectors?**
The audit alone won't: detectors react to who wrote the words, not to the tells it removes. `unbot humanize` with a local base model is the only thing that moved ZeroGPT on our launch post, from 100% to between 15% and 41% when it reworded every paragraph, and barely at all when it couldn't. The surest route is to write it yourself: all six texts by people in our test scored 0%. For personal posts the skill asks you a few questions so it can use your own sentences. Nothing can promise a verdict. Detectors are retrained often and disagree with each other (the same text scored 100% on ZeroGPT and 3% on an open classifier), and they flag human writing too.

**How is this different from humanizer?**
[blader/humanizer](https://github.com/blader/humanizer) is a well-written prompt-only skill built on the same Wikipedia guide. unbot adds a deterministic detector that runs without a model, a score you can gate CI on, safe auto-fixes, `verify` to prove the rewrite kept the facts, `voice` to measure the author's style, and agent guard rules. Many of 1.1's ideas came from reading humanizer, as the credits say.

**How is this different from Vale, write-good or alex?**
Those check general style rules and inclusive language. unbot targets one specific problem, text that reads as generated, with a score, auto-fixes, an agent rewrite pass and agent guard rules. They work well together.

**Does it work on other languages?**
English only for now. The structure rules (rhythm, lists, punctuation) partly carry over; the phrase lists don't.

**Why Python?**
One file, standard library only, runs wherever Claude Code, a CI runner or a laptop already has Python. Nothing to install and no supply chain.

## Credits

- Wikipedia's [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing), maintained by [WikiProject AI Cleanup](https://en.wikipedia.org/wiki/Wikipedia:WikiProject_AI_Cleanup), is the source for most of the patterns.
- [blader/humanizer](https://github.com/blader/humanizer) (MIT) organised those patterns by strength and shaped several 1.1 features: weak tells that need company, the quotation exemption, the informal register, the fact check after a rewrite and the voice sample that overrides the dash rule. Its 5.0 release shaped 1.2: protect first, keep the conclusion, and check your own rewrite.
- [aihxp/humanizer](https://github.com/aihxp/humanizer), [Aboudjem/humanizer-skill](https://github.com/Aboudjem/humanizer-skill), [harshaneel/humanize](https://github.com/harshaneel/humanize), [gabelul/slopbuster](https://github.com/gabelul/slopbuster) and [StealthHumanizer](https://github.com/rudra496/StealthHumanizer) gave 1.2 the invisible-character check, the working-notes rule, the list of human signals to leave alone, and the check for lost negations.
- The [HAP-E corpus](https://huggingface.co/datasets/browndw/human-ai-parallel-corpus) (Reinhart et al., MIT) and the [WasItAIGenerated benchmark](https://huggingface.co/datasets/wasitaigeneratedcom/ai-detector-benchmark-2026-09) (CC BY 4.0) are the data behind `compare`. unbot ships only the statistics, none of the texts.

## Contributing

New patterns and false-positive reports are the most useful contributions. Use the [issue forms](https://github.com/aijacob/unbot/issues/new/choose). Each new pattern needs three real examples and two human sentences it must not flag. See [CONTRIBUTING.md](CONTRIBUTING.md).

```bash
python -m unittest discover -s tests -v
```

## Author

Built by **[Athul Iyju Jacob](https://athuliyjujacob.com)**, marketing lead and independent researcher on brand visibility in AI-generated answers. Also by him: [citable](https://github.com/aijacob/citable), a GEO audit for AI answer engines.

[Apache 2.0](LICENSE) © 2026 Athul Iyju Jacob

**Using unbot in your own project?** If you share it or something built on it, keep the [NOTICE](https://github.com/aijacob/unbot/blob/main/NOTICE) file with it, as the license asks. A visible credit is optional and always welcome:

```md
[![Made with unbot](https://img.shields.io/badge/made_with-unbot-f6f3ec)](https://github.com/aijacob/unbot)
```
