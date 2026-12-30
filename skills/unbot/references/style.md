<!-- unbot-disable-file: this file names the patterns it measures -->
# Style: why clean text can still sound like AI

## What was wrong with unbot 1.2

It looked for phrases. Assistants from 2023 and 2024 leaned on a few dozen famous ones, and a list caught them. The 2026 models have dropped most of them. We ran unbot 1.2.1 over 671 raw English texts by 2026 models and 389 by people, from the [WasItAIGenerated benchmark](https://huggingface.co/datasets/wasitaigeneratedcom/ai-detector-benchmark-2026-09):

| | unbot 1.2.1 score | `style` in 1.3 (held-out texts) |
|---|---:|---:|
| 2026 AI texts called fine | 59% got an A | 23% below the "assistant" line |
| Texts by people called AI-like | | 3% |
| How well it ranks AI above people (AUC; 0.5 is a coin flip) | 0.57 | 0.96 |

So the skill could finish a rewrite, see 100/A and stop, with a text any reader could hear was generated.

## What `style` measures

About thirty things a reader can see and a writer can change: how much sentence length swings, how many sentences run past 30 words, commas, brackets, everyday verbs, loose amounts ("some", "a few"), how many sentences open with "The" or "This", ", ...ing" tails, and connectives such as "rather than", "whether" and "across". `tools/train_style.py` fits a logistic model to them and prints everything below, so you can check it. The weights sit in `unbot.py`; nothing is downloaded when you run it.

The number is a percentile. 97 means the text is more assistant-like than 97% of the held-out texts by people. From 95 up it says "Reads like an assistant wrote it", from 85 "Leans toward assistant prose".

Short texts scatter more, so the line moves with length. At 100 words it catches a bit over half of AI texts, at 450 about nine in ten.

It needs 100 words of English prose, and it skips reference pages: three or more headings over short lines, lists and code. A README like that has no rhythm to measure. We learned this the hard way when an early version called the Kubernetes and jq READMEs assistant-written.

**Training:** matched pairs from [HAP-E](https://huggingface.co/datasets/browndw/human-ai-parallel-corpus) (blogs, news, papers and fiction by people, and what GPT-4o and Llama 3 70B wrote from the same openings), plus half of the 2026 benchmark. Texts under a non-commercial licence were only used for testing.

**Held-out results:**

| Texts | Said "assistant" |
|---|---:|
| 2026 models | 77% |
| GPT-4o and Llama 3 70B, matched pairs | 66% |
| People in the 2026 benchmark | 3% |
| of those, English learners | 1% |
| People in the matched pairs: blogs / news / fiction / academic | 3% / 7% / 7% / 11% |

The 95 line was set on the held-out texts by people, so an overall 5% there is by design. Academic prose gets flagged most, and of 16 well-known READMEs one is still flagged (Flask's, 148 words). People do write that way.

## Editing against rebuilding

We took five held-out AI texts (a product tip, a rental listing, an email, a review and an opinion piece) and rewrote each one twice: once with the 1.2 method, sentence by sentence, and once from notes as SKILL.md now says. Then two open detectors that unbot has no part in scored them: [Desklib](https://huggingface.co/desklib/ai-text-detector-v1.01) and [Fakespot](https://huggingface.co/fakespot-ai/roberta-base-ai-text-detection-v1).

| | Draft | Edited (1.2) | Rebuilt (1.3) |
|---|---:|---:|---:|
| Flagged by at least one detector | 5 of 5 | 4 of 5 | 1 of 5 |
| Desklib, average | 86% | 57% | 26% |
| Fakespot, average | 61% | 45% | 8% |
| `style` percentile, average | 94 | 93 | 48 |
| Draft wording still in it | | 19% to 63% | 0% to 8% |

The one that stayed flagged was a short, polite email, which leaves little room to move.

Others found the same thing. The authors of [humanizer_academic](https://github.com/matsuikentaro1/humanizer_academic) report that rewording a section in place never changed a commercial detector's verdict, and that deleting repeats and writing again from a list of claims changed about half to two thirds of them.

## Limits

- Five texts, one assistant, two open detectors. The same assistant wrote both versions and knew what was being tested. Read it as a direction. We didn't run these through ZeroGPT, GPTZero or Pangram.
- `style` says how a text reads. It can't say who wrote it, and people who write even, formal prose will land high. Don't use it to accuse anyone.
- Text run through commercial humanizers mostly passes `style` (15% to 46% flagged), and much of it reads badly. A low number isn't the same as good writing.
- Rebuilt text sounds natural partly because it's looser, and looseness lets things in that nobody said. The claim-by-claim check in SKILL.md is there for that, and `verify` can't do it for you.
- English only.

## Phrases added in 1.3

`PHR015`, `PHR016`, `PHR017` and `STR012` cover what turned up in the 2026 texts and almost never in the ones by people. We tried about 40 candidates and left out most of them. Two results worth knowing:

- "Load-bearing", the word readers complain about most in 2026, appears in none of the 671 texts. It's a habit of chat and coding sessions. The rule is there because readers react to it.
- "Is exactly where", "for example," and "if you" are more common in human writing, whatever the lists say.

## Tools we read for this release

[blader/humanizer](https://github.com/blader/humanizer), [stephenoffer/human-voice](https://github.com/stephenoffer/human-voice) (fix shape and substance before words, keep edits to human text small, your own reply counts too), [matsuikentaro1/humanizer_academic](https://github.com/matsuikentaro1/humanizer_academic) (rebuild from claims, check shared wording), [hardikpandya/stop-slop](https://github.com/hardikpandya/stop-slop), [conorbronsdon/avoid-ai-writing](https://github.com/conorbronsdon/avoid-ai-writing), [jman4162/slopscore](https://github.com/jman4162/slopscore), [eric-sabe/slop-lint](https://github.com/eric-sabe/slop-lint), [prefectlabs/dslop](https://github.com/prefectlabs/dslop), [benjaminjackson/sloplint](https://github.com/benjaminjackson/sloplint), [bradleydwyer/sloppy](https://github.com/bradleydwyer/sloppy) and [johnsaigle/sloppy-syntax](https://github.com/johnsaigle/sloppy-syntax). No code or text was copied.
