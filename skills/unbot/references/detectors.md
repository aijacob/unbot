# How AI detectors work, and what `humanize` does about it

Read this when a user asks why text that unbot scores A still comes back as AI from ZeroGPT, GPTZero or a similar service, or before you run `unbot humanize`.

## Two kinds of detector

**Zero-shot statistics.** These score how predictable the text is to a language model.

- Perplexity is how surprised a model is by each next word. Generated text tends to pick likely words, so its perplexity is low.
- Burstiness is how much that surprise varies from sentence to sentence. People mix plain and odd sentences; models keep an even level.
- GLTR counts how many words fall in the model's top 10 or top 100 guesses.
- Binoculars divides perplexity by a second model's "cross-perplexity", which corrects for topics that are predictable to everyone.

The original GPTZero and ZeroGPT were described this way: per-sentence perplexity plus burstiness from a GPT-2-sized model.

**Trained classifiers.** Today's commercial detectors are mostly classifiers trained on large sets of human and model text. ZeroGPT says its current model is "trained on all languages and multiple LLM models". They give a score for the document and highlight the sentences they think a model wrote.

## What we measured

We ran the same texts through ZeroGPT and through open detectors in December 2026.

| Text | ZeroGPT | GPT-2 perplexity | Binoculars | Desklib (open classifier) |
|---|---:|---:|---:|---:|
| Human answers and essays (6) | 0% | varied | human | human |
| ChatGPT and Claude texts (7) | 100% | low | AI for most | AI |
| A launch post an assistant rewrote to remove every tell (unbot 100/A) | 100% | 90 (human range) | 1.13 (human) | 3% |
| The same post, also lowercase, with typos, or chattier | 100% | | | |
| The same post through `unbot humanize`, every paragraph reworded (3 runs) | 15%, 16%, 41% | | | |
| The same post through `unbot humanize`, one or more paragraphs kept (6 runs) | 69% to 100% | | | |

Three things follow.

1. ZeroGPT isn't scoring perplexity. The cleaned post was the least predictable text in the set and still scored 100%.
2. Edits by an assistant don't move it, including good ones. Five rewrites of four texts that matched people on almost every trait in `human-writing.md` still scored 100%. Lowercase, typos, synonyms, run-on sentences and a deliberately casual rewrite by an assistant all stayed at 100%.
3. What moves it is who wrote the words. A rewrite by a base model, a model that was pretrained but never instruction-tuned, dropped the same post to between 15% and 41%, but only when every paragraph was reworded. When we then hand-edited one of its sentences with an assistant, that sentence was flagged again.

**Later, with open detectors.** Writing again from notes, with the draft closed, did move two open detectors on five texts: 5 of 5 drafts were flagged, 4 of 5 after sentence-by-sentence edits, 1 of 5 after a rebuild (`style.md`). We haven't repeated that on ZeroGPT, so for ZeroGPT the table above still stands.

This matches published work. Instruction tuning leaves a consistent fingerprint. In "Base Models Look Human To AI Detectors" (2026), base-model text was judged human about 97% of the time by a commercial detector, against about 30% for the tuned model's text. Paraphrasing with a model that writes like people, rather than like an assistant, is also how the strongest attacks in the RAID benchmark and in "Adversarial Paraphrasing" work.

## What `unbot humanize` does

1. Swaps links, code, URLs, HTML and bold spans for placeholders the model can't change.
2. Asks a local base model to rewrite each paragraph, several times.
3. Throws away any candidate that drops or adds a number, drops or adds a name, changes a quotation, loses or adds a "not", changes how certain the claim is, loses a placeholder, adds a dash or a tell, drifts in meaning, or barely changes. The prompt alternates between plain and chatty examples until something passes.
4. Of the candidates that pass, keeps the one that rewords the most, because wording close to the draft carries the draft's fingerprint. When none survives, it keeps the original paragraph and says so.
5. Runs `verify` on the result.

Detectors judge the whole text, so every paragraph that is kept unchanged makes the result more likely to be flagged.

## Running it

Use this only when the text has to pass a detector, after a rebuild (`rebuild.md`) hasn't been enough.

1. Finish the rewrite and `verify` as usual.
2. Run `python3 scripts/unbot.py humanize rewrite.md --options options.json`. It needs a local base model (pretrained, not instruction-tuned), for example `ollama pull llama3.2:3b-text-q4_K_M`, or `--url` pointing at any server with an OpenAI-style `/v1/completions` endpoint serving one. Add `--sample` with the author's own writing when you have it, and `--keep` with product names written in lower case.
3. Read every option against its original paragraph and set `pick` to the one that says the same thing and makes sense. A small base model often writes a sentence that keeps every name and number and still means something else, or nothing. Choosing is safe; rewording isn't. If no option is right, run it again with another `--seed`, or set `pick` to 0 to keep the paragraph.
4. Run `python3 scripts/unbot.py humanize rewrite.md --apply options.json --out final.md`, then `verify original.md final.md`. It must pass.
5. Don't edit the humanized text yourself. Every sentence you touch reads as AI again. Ask the user to change a word by hand if one is wrong, or better, to type that sentence themselves.
6. Tell the user which paragraphs were kept unchanged. Detectors judge the whole text, so a kept paragraph can pull the score back up.

If no base model is available, say so. Don't promise that rewording will get past a detector.

## Limits

- No tool can promise a detector's verdict. Detectors are retrained, and they disagree with each other; the same text scored 100% on ZeroGPT and 3% on Desklib.
- Detectors also flag human writing. Published audits put ZeroGPT's false-positive rate on human essays well above its advertised figure, so a high score proves nothing on its own.
- A small base model writes less smoothly than an assistant, and it can keep every fact and still garble a sentence. In one of the 16% runs, "readers stop trusting a page the moment it sounds generated" came back as nonsense. Use `--options`, read each version against the original and pick.
- This is one post on one detector, with a handful of runs. Treat the numbers as a direction, not a promise.
- `humanize` is for the user's own copy. It doesn't change what a course or publication requires you to disclose.

## Sources

- GPTZero, "Perplexity and burstiness": https://gptzero.me/news/perplexity-and-burstiness-what-is-it/
- Gehrmann et al., GLTR (2019): https://arxiv.org/abs/1906.04043
- Hans et al., Binoculars (2024): https://github.com/ahans30/Binoculars
- Verma et al., Ghostbuster (2023): https://bair.berkeley.edu/blog/2023/11/14/ghostbuster
- Thinkst, ZipPy (compression-based detection): https://github.com/thinkst/zippy
- Dugan et al., RAID benchmark (2024): https://github.com/liamdugan/raid
- Lu et al., SICO (2023): https://arxiv.org/abs/2305.10847
- Adversarial Paraphrasing (2025): https://arxiv.org/abs/2506.07001
- Base Models Look Human To AI Detectors (2026): https://arxiv.org/abs/2605.19516
- HC3 human and ChatGPT answers: https://huggingface.co/datasets/Hello-SimpleAI/HC3
