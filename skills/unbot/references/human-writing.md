<!-- unbot-disable-file: this file quotes the patterns it describes -->
# What people do that assistants don't

Measured, not guessed. Read it before a rewrite, then use `unbot compare DRAFT --genre personal` to see where the draft stands.

## The evidence

**Same prompt, two writers.** The [HAP-E corpus](https://huggingface.co/datasets/browndw/human-ai-parallel-corpus) (Carnegie Mellon) takes the first 500 words of a text a person wrote and has a model write the next 500. We compared about 8,300 real continuations with GPT-4o's and Llama 3 70B Instruct's, across blogs, news, academic papers, fiction, podcasts and scripts.

**Newer models.** Those models are from 2024, so we checked every finding against the [WasItAIGenerated benchmark](https://huggingface.co/datasets/wasitaigeneratedcom/ai-detector-benchmark-2026-09) (September 2026): 389 texts by people and 705 raw texts from about 60 models, including GPT-6, Claude Opus 5.5 and Gemini 3.8. Its people and models did not write on the same topics, so its gaps are rougher.

## What held up in both

Medians. "Blogs and news" is the matched corpus; "2026" is the second one.

| Trait | People, blogs | GPT-4o, blogs | People, news | GPT-4o, news | People, 2026 set | AI, 2026 set |
|---|---:|---:|---:|---:|---:|---:|
| Sentence length variation | 61% | 37% | 50% | 33% | 57% | 38% |
| Sentences of 10 to 24 words | 48% | 66% | 48% | 65% | 45% | 67% |
| Words of 8 or more letters | 9% | 17% | 16% | 24% | 13% | 25% |
| Abstract nouns per 1,000 words | 11 | 31 | 19 | 48 | 24 | 53 |
| ", ...ing" tails per 1,000 words | 0 | 10 | 2 | 11 | 0 | 4 |
| Lists of three per 1,000 words | 4 | 8 | 4 | 8 | 2 | 9 |
| Plain verbs per 1,000 words | 30 | 8 | 19 | 4 | 23 | 4 |
| Different words in the first 250 | 60% | 67% | 62% | 68% | 53% | 65% |

On held-out texts, people were outside the normal range on 0.7 of nine traits on average. GPT-4o was outside on about 5, Llama on about 2.5, and the 2026 models on about 4 (people in that set: 1.2). No single trait decides anything; three or more together is what a reader notices.

## What to do with it

1. **Let sentence lengths swing.** An assistant's sentences sit between 10 and 24 words. People write six words, then thirty-one. Join two sentences that belong together with "and", "but", "so" or "because", and leave a short one alone next to it. Don't chop everything into fragments; that is just as even.
2. **Use the verb you'd say.** Get, go, say, make, think, want, give. "The team conducted an evaluation" is "we tried it".
3. **Turn nouns back into verbs.** Words ending in -tion, -ment, -ness and -ity pile up two to three times as fast in AI text. "Improvement of retention" is "fewer people left".
4. **Say why, with "because".** 44% of the blog and news texts by people use it, against 11% by AI (35% against 18% in the 2026 set). "Since", as a reason or a date, is 25% against 6%. Assistants imply the reason with a trailing "-ing" clause instead: ", making it easier to...". Write "because it's easier to".
5. **Repeat the word.** People say "the tool" five times. Assistants reach for "the platform", then "the solution".
6. **Count things in words.** "Three", "four", "a couple of", "last year", "two weeks ago", "a lot of". People place things in time and number even when it isn't the point. Use the ones the author has; never invent them.
7. **Report who said it.** "Said" and "told" appear in 66% of the texts by people and 28% of the AI ones. "She told me it was broken" beats "concerns were raised".
8. **Stop when you're done.** GPT-4o ended 39% of its blog and news texts on hope, a journey, a legacy or a promise. People did that 2% of the time. They end on the last thing that happened, or in the middle of a thought.
9. **Two is enough.** Keep a list of three only when there are three things.

## Words only assistants love

In the matched corpus these turned up in more than one GPT-4o text in ten, and in almost none by people: *testament, tapestry, resilience, amidst, reminder of, a sense of, the weight of, solace, palpable, narrative*. Newer models have dropped most of them. What gives a 2026 model away is quieter: *rather than* (15% of texts against 2%), *remains* (13% against 2%), *ultimately* (8% against 1%), *significant*, *potential*, *critical*, *approach*, *framework*, and the missing everyday phrases: *going to*, *have to*, *able to*, *I think*, *a lot of*.

## What didn't hold up

These are common advice. The data doesn't support them.

- **"Dashes mean AI."** In both corpora people used dashes at least as often as most models did. Readers do associate them with AI, so unbot still reports a habit of them, at low weight.
- **"In other words" and "there are several factors".** People write these as often or more often. We built rules for them and took them out.
- **Exclamation marks and self-answered questions.** People use both more. unbot now counts them only next to a stronger tell.
- **Typos, slang and lowercase.** They change none of the traits above, and they didn't move a detector either.

`unbot style` puts these traits and about twenty more into one reading; see `style.md`.

## Limits

- The people in the matched corpus are mostly American, and the blogs are from the early 2000s. Fiction is public domain.
- The ranges come from samples of about 500 words. Under 200 words they jump around.
- Some people naturally write even, formal prose, second-language writers and many technical writers among them. Being outside a range is not a fault, and it says nothing about who wrote a text.
- Matching people on every trait makes a text read better. It did not change ZeroGPT's verdict: five assistant rewrites of four texts, all written this way, still scored 100%. See `detectors.md`.

## Related research

- Reinhart et al., "Do LLMs write like humans? Variation in grammatical and rhetorical styles" (PNAS 2025): https://arxiv.org/abs/2410.16107. Found the same participial clauses (5.3 times the human rate in GPT-4o) and nominalisations (2.1 times), and that base models sit much closer to people.
- "Interpretable Stylistic Variation in Human and LLM Writing Across Genres, Models, and Decoding Strategies" (2026): https://arxiv.org/abs/2604.14111. Vocabulary spread was the strongest single feature, and genre shapes style more than who wrote it, which is why `compare` asks for one.
