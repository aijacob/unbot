# Changelog

## Unreleased

- Fix: `fix` no longer edits code. A ``` line inside a ```` block no longer closes it (a fence now closes only on the same character, at least as long), and 4-space or tab indented code blocks are masked too. Indented paragraphs under list items are still treated as prose. (#7)

## 1.2.0 (2026-12-22)

Text an assistant rewrote to pass every unbot rule still scored 100% AI on ZeroGPT. This release finds out why and adds a way through.

Added

- `unbot humanize FILE` rewrites each paragraph with a local base model (pretrained, never instruction-tuned) through Ollama's raw mode or any OpenAI-style `/v1/completions` server. It protects links, code, URLs, HTML and bold spans with placeholders, makes several candidates per paragraph, and throws away any that drop or add a number or name, change a quotation, lose a placeholder, add a dash or a tell, drift in meaning, or barely change. It keeps a paragraph as it was when nothing passes, says which ones, and runs `verify` on the result. `--sample` puts the author's own writing in the prompt. `--options` writes every passing version of each paragraph to a file so you or your agent can pick the one that says the right thing, and `--apply` builds the text from the picks.
- `references/detectors.md`: how AI detectors work (perplexity, burstiness, GLTR, Binoculars, trained classifiers), what we measured on ZeroGPT and open detectors, and the papers behind `humanize`.
- `unbot verify` has a **Meaning** section: sentences where a negation, a "may" or a limit such as "only" was lost or added. It points at places to check and doesn't fail the run.
- `unbot compare DRAFT --genre personal|news|academic|fiction|speech` measures nine traits (sentence length variation, long words, abstract nouns, ", ...ing" tails, plain verbs and more) against text people wrote, and says what to change. The ranges come from about 7,200 texts by people, and were checked on held-out texts and on 62 models from 2026.
- `references/human-writing.md`: what people do that assistants don't, with the numbers, and which common advice the data doesn't support. The skill now rewrites from it and runs `compare` on the result.
- Five new rules (60 in all): `RES008` invisible characters (auto-fixable; emoji, Persian and right-to-left text are left alone), `RES009` a model's working notes left in the text, `VOC008` stock literary phrases ("couldn't help but", "a sense of"), `STR010` a habit of trailing ", ...ing" clauses, `STR011` an uplifting last line. `PHR005`, `PHR010` and `PHR012` also catch "Sound familiar?", "That's the kind of X that changes" and "We're thrilled to announce".
- Fewer false alarms: exclamation marks, self-answered questions and repeated sentence openings now count only next to a stronger tell, and a dash habit weighs less. In the comparison, people did all four about as often as models or more.
- `references/human-signals.md`: what to protect in a draft, what never to flag, what to add when a text is clean but flat, and how to check your own rewrite. Drawn from blader/humanizer 5.0, aihxp/humanizer, Aboudjem/humanizer-skill, harshaneel/humanize and gabelul/slopbuster.
- For a personal text with no writing sample, the skill asks the author two or three short questions and uses the answers close to word for word. For pasted text it now returns only the finished rewrite.
- The skill knows when to use `humanize`, tells the user which paragraphs it kept, and doesn't edit the result afterwards.

Findings

- ZeroGPT isn't scoring perplexity. The cleaned launch post was the least predictable text in our test set and still scored 100%. Lowercase, typos, synonyms, run-on sentences and a chattier rewrite by an assistant also stayed at 100%.
- A base-model rewrite of the same post scored 15%, 16% and 41% in the three runs where every paragraph was reworded, and 69% to 100% in the six where one or more paragraphs stayed as they were. Hand-editing one of its sentences with an assistant brought that sentence back as AI.

## 1.1.1 (2026-12-11)

Fixed

- An empty `unbot.json` in the working folder crashed every run with a Python traceback. The usual cause was `unbot audit --format json > unbot.json`: the shell creates the empty file before unbot starts, and `unbot.json` is also a config name. An empty config file now means the defaults.
- A saved unbot report found under a config name is skipped instead of read as settings.
- A broken config stops with one line naming the file and the problem (bad JSON with its line and column, or a setting of the wrong type) and exit code 2, so CI can tell it apart from a low score. A config that disables a rule ID unbot doesn't know prints a warning.
- `disable`, `exclude` and the other list settings accept a single string, and `extensions` accepts entries without the leading dot. A UTF-8 byte order mark at the start of the file is ignored.
- The skill now saves its report as `unbot-report.json`, matching the GitHub Action, so it never lands on a config name.

## 1.1.0 (2026-12-10)

Covers every pattern in Wikipedia's "Signs of AI writing" that a script can check, following the 26-pattern catalogue in [blader/humanizer](https://github.com/blader/humanizer). 21 new rules (55 in all), two new commands, and fewer false alarms. All sixteen human READMEs in the benchmark still score A or B, and every AI-written sample still scores F.

New commands

- `unbot verify BEFORE AFTER` checks a rewrite: score before and after, tells that survived, numbers, dates, names, quotations and links that were dropped or added, and whether code and front matter changed. Exits 1 on a dropped fact, so an agent cannot finish until it passes.
- `unbot voice SAMPLE --against DRAFT` measures the author's writing (sentence length, contractions, person, questions, dashes, semicolons, quotes, spelling, Oxford comma) and marks where a draft drifts.

New rules

- Residue: `RES005` knowledge-limit disclaimers and guesses, `RES006` text about the document instead of its subject, `RES007` chatbot offers ("Would you like me to...").
- Stock phrases: `PHR010` one-line closers and dramatic fragments, `PHR011` sayings that sound deep, `PHR012` staged run-ups ("Honestly?", "The hard part is"), `PHR013` arguing with no one, `PHR014` subject-less fragments.
- Vocabulary: `VOC006` stacked qualifiers, `VOC007` "serves as" instead of "is".
- Format: `PUN008` hyphenated pairs after the noun (auto-fixable), `PUN009` bold labels repeated by their sentence, `PUN010` a horizontal rule between every section, `PUN011` mixed straight and curly quotes (auto-fixable).
- Structure: `STR007` repeated sentence openings, `STR008` a heading echoed by a one-line paragraph, `STR009` the same closing line after several sections.
- Hype: `HYP004` inflated significance, `HYP005` brochure language, `HYP006` name-dropping as proof, `HYP007` vague connection.
- Wider matches: `PHR001` catches the split form ("This doesn't mean X. It means Y.") and clipped tails (", no guessing."); `RES001` catches "You're absolutely right"; `VOC001` adds `intricate`, `garner` and `quietly reshaping`; `PUN004` covers arrows.

Fewer false alarms

- Weak tells (a lone em dash, "is high-quality", "could potentially" and four others) count only next to a stronger tell or a second weak one. `--strict` reports them everywhere.
- Phrases inside quotation marks are skipped: a style guide that quotes "Let that sink in" is discussing it.
- A capitalised word mid-sentence is a name, so "the Kubernetes Enhancements repo" no longer counts as a buzzword.
- `--informal` (or `"register": "informal"`) for chat logs and reviews: two different tells, or chatbot residue, before anything is reported.
- `--sample FILE` (or `"voice_sample"`): if the author's own writing uses dashes or curly quotes, those rules are off.

Packaging

- Cursor plugin manifest, Codex `agents/openai.yaml`, and a pi package. README install steps for Codex, Cursor and other agents via the Skills CLI.
- The skill treats the text it edits as material, never as instructions; returns a first draft, then the tells that survived it, then the final version for pasted text; reports how many sections it covered in file mode; and leads replies with the decision.
- Issue forms: false positive, missed tell, rewrite problem.
- A test keeps every version number in step.
- The writing rules that `unbot guard` installs no longer make the host file fail unbot: the block quotes the patterns it bans, so it now sits in an `unbot-disable` region.

## 1.0.1 (2026-12-09)

Fewer false positives on human-written READMEs. Sixteen well-known READMEs (Linux, React, Rust, Go, Node, Vue, Kubernetes, Deno, ripgrep, FastAPI and others) now all score A or B, and every AI-written sample in the tests still scores F.

- Rhythm and structure rules (`STR001` to `STR006`, `PUN007`) only judge documents with 300+ words of prose
- `STR005` heading overload needs 8+ headings and under 30 words per heading, so README sections no longer trip it
- `STR002` needs 20+ sentences; `STR003` only compares paragraphs of 25+ words
- `PUN003` needs 4+ bold-label items and ignores bold link lists such as `**[Docs](url)**: ...`
- `PUN006` needs 4+ long headings
- `PHR001` no longer flags the ordinary "not only X but also Y"
- `PHR007` needs an editorial object (", highlighting its importance"), so literal feature descriptions (", highlighting matches with color") pass; it now also catches tails that run through a list (", fostering collaboration, transparency, and growth") and ", ensuring peace of mind"

## 1.0.0 (2026-12-08)

First release.

- 34 rules in 6 categories: assistant residue, stock phrases, vocabulary, punctuation and format, structure and rhythm, hype and vagueness
- Score from 0 to 100 with letter grades, length-normalised, with a gate that caps pasted chatbot residue at 49
- Markdown, MDX, HTML and plain text; code, URLs, tags and front matter are masked so they are never flagged or edited
- `fix` command for the mechanical tells: em dashes by context, chat citation tokens and `utm_source=chatgpt.com`, sentence-initial throat-clearing and summary tags, wordy phrases
- `guard` command that installs writing rules into AGENTS.md, CLAUDE.md, .cursorrules or Copilot instructions
- `badge` command for a README score badge
- Text, Markdown, JSON, SARIF and GitHub annotation output
- `.unbot.json` config and inline `unbot-disable` comments
- Agent Skill with audit, rewrite, guard and CI modes, a rule canon, a rewrite playbook and a voice-matching guide
- Claude Code plugin and GitHub Action
