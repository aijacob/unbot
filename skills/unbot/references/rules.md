<!-- unbot-disable-file: this file quotes every pattern it describes -->
# unbot rules

64 rules in 6 categories. Each rule has a permanent ID. Per-hit rules add weight for every match; document rules fire once per file when a pattern dominates. The rhythm and structure rules (all `STR` rules, plus `PUN007`) only run on documents with at least 300 words of prose, because a short README with one-line sections tells you nothing about rhythm.

## How the score works

- Each per-hit finding adds weight by severity: high 8, medium 3, low 1.
- Weights are divided by length (per 1,000 words, with a 300-word floor so a short post is not judged on two sentences).
- Each document-level finding adds a fixed amount: medium 6, low 3.
- Score = `100 × e^(−density / 50)`, rounded. Grades: A 90+, B 80+, C 70+, D 60+, F below 60.
- **Gate.** Any `RES001`, `RES002` or `RES003` finding caps the score at 49. Pasted chatbot residue is never acceptable in published text, however clean the rest is.
- **Weak alone.** `PUN001`, `PUN008`, `PUN011`, `VOC006`, `HYP007`, `RES006`, `PHR014`, `PHR009`, `STR007` and `PUN007` describe choices a careful writer makes on purpose. A per-hit weak finding is reported only when a stronger finding, or a second weak one, sits in the same paragraph or list item. `PUN011` needs any stronger finding in the file. `--strict` (or `"strict": true`) reports them everywhere.
- **Quotations.** A per-hit finding that sits entirely inside double quotation marks (straight or curly, up to 200 characters) is skipped: the writer is discussing the phrase, not using it. Citation artifacts (`RES002`) and placeholders (`RES003`) count anywhere.
- **Overlap.** A rule added in 1.1 or later does not fire on a phrase an older rule already matched in full, so a phrase is not counted twice.
- **Informal register.** With `--informal` (or `"register": "informal"`), chatbot residue always counts, but other findings are reported only when at least two different per-hit rules fire in the file, and file-level rhythm rules are off. Chat messages, comments and reviews have their own register.
- **Voice sample.** With `--sample FILE` (or `"voice_sample"`), unbot measures the author's own writing. If it has 2 or more dashes per 1,000 words, `PUN001` and `PUN002` are off. If it uses curly quotes, `PUN011` is off. If it has 6 or more exclamation marks per 1,000 words, `PUN007` is off.

Code blocks, inline code, URLs, link targets, HTML tags, `<script>`, `<style>`, `<pre>` and front matter are masked before any rule runs.

## Style

`audit` also reports a style reading for each file with 100 or more words of English prose: "people", "leaning" or "assistant". Reference pages (three or more headings over short lines, lists and code) are skipped. It isn't part of the score. When it says "assistant", an A or B no longer gets the verdict "Reads human", and `--fail-style` (`fail-style: true` in the Action) makes the run fail. What it measures and how well: `style.md`.

## Configuration

Put `.unbot.json` in the directory you run unbot from (or pass `--config`):

```json
{
  "disable": ["PUN001", "STR005"],
  "allow_words": ["robust", "landscape"],
  "extra_words": ["synergize", "best-of-breed"],
  "exclude": ["docs/legal/*", "CHANGELOG.md"],
  "extensions": [".md", ".mdx", ".html"],
  "fail_under": 80,
  "strict": false,
  "register": "informal",
  "voice_sample": "docs/my-writing.md"
}
```

- `disable`: rule IDs to skip everywhere.
- `allow_words`: words or phrases never flagged (terms of art in your field).
- `extra_words`: your own banned words, reported as `VOC001`.
- `exclude`: glob patterns matched against the relative path or file name.
- `fail_under`: default threshold for `audit` when `--fail-under` is not given.
- `strict`: report weak tells even when they appear alone.
- `register`: `"informal"` for chat logs, comments and reviews.
- `voice_sample`: a file of the author's own writing; see "Voice sample" above.

An empty config file means the defaults. A broken one (bad JSON, or a setting of the wrong type) stops unbot with exit code 2 and a message naming the problem. `unbot.json` is also read as a config, so save reports under another name such as `unbot-report.json`; a saved report found under a config name is skipped.

Inline control, in Markdown or HTML comments:

```markdown
<!-- unbot-disable-next-line VOC002 -->
<!-- unbot-disable-line -->
<!-- unbot-disable PUN001 --> ... <!-- unbot-enable -->
<!-- unbot-disable-file -->
```

Omitting the rule IDs suppresses every rule.

---

## Assistant residue (RES)

Text that only exists because it was pasted out of a chat window.

### RES001

**Chatbot boilerplate left in the text.** High, gate.

Matches: "As an AI", "I hope this helps", "I'd be happy to help", "Let me know if you'd like", "Feel free to ask", "Great question", sentence-initial "Certainly!", "Absolutely!", "Of course!", "Sure! Here's", "Here's a revised version", "As of my last knowledge update", "up to my last training update", "I cannot browse", "You're absolutely right", "Should I continue?".

Why: it is conversation addressed to the person who prompted the model. In a published page it tells every reader the text was pasted. There is no context where it belongs.

Fix: delete the sentence. If it carried information (a cutoff date), replace it with the real date.

### RES002

**Chat citation or tracking artifacts.** High, gate. Auto-fixable.

Matches: `utm_source=chatgpt.com` (and openai, perplexity, copilot.com, claude.ai, gemini), citation tokens like `:contentReference[oaicite:0]{index=0}`, `[oaicite:3]`, `citeturn0search1`, `turn0news4`, `【12†source】`, `[cite_start]`, `[cite: 4]`. Scanned in URLs too; code blocks are skipped.

Why: these are rendering markers from chat interfaces and analytics tags added when a link is copied from an AI answer. They are invisible to the writer and obvious to anyone who hovers a link.

Fix: `unbot fix --write` removes the tokens and the tracking parameter, keeping any other query parameters.

### RES003

**Unfilled template placeholder.** High, gate.

Matches: square-bracket placeholders that start with insert, your, add, company, client, product, name, date, link, url, author, title, brand, topic, number, placeholder, tbd or todo. Task-list boxes `[x]` and real links are ignored.

Why: a placeholder in published text means nobody read it before it shipped.

Fix: fill it in or remove the sentence.

### RES004

**Announces what the text will do.** Medium.

Matches: "In this article, we will explore", "This guide delves into", "Let's explore the key".

Why: the opening line is the most valuable spot in any text. Spending it on a table of contents in sentence form delays the point.

Fix: start with the first real point.

### RES005

**Knowledge-limit disclaimer or guess.** Medium.

Matches: "While specific details about X are limited", "based on available information", "not widely documented", "in the provided sources", "maintains a low profile", "keeps her personal life private", "it is believed that", "she likely grew up / studied / began".

Why: the model noting where its knowledge ends, then filling the gap with something plausible. Readers take the guess as fact.

Fix: say what the source does not show ("The sources don't give her birthplace"), or cut the sentence.

### RES006

**Describes the document instead of its subject.** Low, weak alone.

Matches: "The table below compares", "This section is organised by", "Below is a breakdown of", "compiled from various sources", "anything we could not confirm is flagged", "was added to replace".

Why: the reader can see the table. Narrating the layout, the method or the previous version spends a sentence on the writer's process instead of the subject. Change logs and migration guides are the exception for "replaced".

Fix: describe the subject. State a convention only when the reader cannot infer it.

### RES007

**Chatbot offer to do more.** Medium.

Matches: "Would you like me to", "Do you want me to", "Want me to ...?", "Shall I continue", "If you'd like, I can", "I can also help / create / draft".

Why: the closing offer of a chat reply. Published text has nobody to offer it to.

Fix: delete it. A real offer in an email ("I can send the deck Monday") is specific and rarely matches.

### RES008

**Invisible characters.** Low, auto-fixable.

Matches: zero-width spaces, word joiners, soft hyphens, a byte order mark in the middle of the file, Unicode tag characters, and direction marks in a file with no right-to-left text. Joiners inside emoji, Persian or Indic text are left alone, and so is code. One finding per line, however many characters it holds.

Why: they come along with copy-paste from chat windows, web pages and word processors. They break search and diffs, and they prove nothing about who wrote the text.

Fix: `unbot fix` deletes them. The visible text doesn't change.

### RES009

**Working notes left in the text.** Medium.

Matches: "Let me think through this", "The user wants me to", "Step 1: Analyze the request", stray `<think>` tags.

Why: this is a model's planning, pasted along with its answer.

Fix: delete it and keep the conclusion.

## Stock phrases (PHR)

### PHR001

**"Not X, but Y" contrast template.** Medium.

Matches: "It's not just X, it's Y", "It's not X. It's Y.", "isn't just", "not just X but Y", "more than just X: it's Y", the split form "This doesn't mean X. It means Y.", and the clipped tail ", no guessing." / ", no fuss.". The ordinary English "not only X but also Y" and pricing lines like ", no credit card required" are not flagged.

Why: the most recognisable sentence shape in generated prose. It invents a position nobody held (X) to make Y sound like an insight.

Fix: state Y directly. If someone really believes X, name them and show why they're wrong.

### PHR002

**Throat-clearing before the point.** Medium. Auto-fixable at sentence start.

Matches: "It's important to note that", "It's worth noting", "It's worth mentioning", "It should be noted", "Needless to say", "It goes without saying", "Interestingly,", "It's no secret that", "It's clear that".

Why: every one of these delays the fact and adds nothing. If it is important, the reader will see that.

Fix: delete the lead-in. `unbot fix` does this when the phrase opens a sentence and capitalises what follows.

### PHR003

**Stock opener.** Medium.

Matches: "In today's fast-paced world", "In the ever-evolving landscape of", "In an era where", "Imagine a world", "Picture this", "Have you ever wondered", "Look no further", "Let's dive in", "Without further ado", "Buckle up", "Welcome to the world of", "Whether you're a beginner or an expert".

Why: openers that fit any topic signal that nothing specific follows.

Fix: open with a claim, a number or a scene that only fits this piece.

### PHR004

**Stock closer or summary tag.** Medium. "In conclusion," style tags are auto-fixable at sentence start.

Matches: "In conclusion", "In summary", "To sum up", "All in all", "At the end of the day", "The bottom line is", "Only time will tell", "The possibilities are endless", "Ahead of the curve", "The future is bright", "Embrace the future", "Happy coding!".

Why: a summary of what the reader just read is padding, and a future-is-bright line is a shrug.

Fix: end on the last useful sentence. If a summary is needed (long reports), make it a list of the actual decisions.

### PHR005

**Engagement-bait line.** Medium.

Matches: "Let that sink in", "Here's the thing", "Here's the kicker", "The best part?", "Read that again", "Hot take:", "Spoiler:", "No fluff", "Trust me,", "This changes everything", "Plot twist:", "And here's why", "Stop scrolling", "This is huge".

Why: social-feed filler. It asks for attention instead of earning it.

Fix: delete it. The sentence after it is usually the real one.

### PHR006

**Dead metaphor or filler idiom.** Low.

Matches: "plays a pivotal/crucial/key role", "serves as a testament", "stands as a", "paves the way", "a double-edged sword", "tip of the iceberg", "at the forefront of", "a wide range of", "a deep dive", "take it to the next level", "unlock the full potential", "harness the power", "navigate the complexities", "in the realm of", "when it comes to", "shed light on", "stand out from the crowd", "in the heart of", "comes into play", "at its core".

Why: these phrases describe importance without saying what happens.

Fix: name the mechanism or the result.

### PHR007

**Participial tail that editorialises.** Medium.

Matches: a comma followed by "highlighting", "underscoring", "emphasizing", "showcasing", "reflecting", "fostering", "demonstrating", "solidifying", "reinforcing", "cementing", "signaling", "illustrating" or "symbolizing" with an abstract object within a few words (its importance, the need, their commitment, growth, a shift), plus "marking a new/turning/significant", "paving the way", "ensuring peace of mind", "ensuring a seamless", "making it a go-to/must/perfect" and "contributing to the broader/growing". A literal description such as ", highlighting matches with color" is not flagged.

Why: models attach a significance clause to sentences that already ended. The clause asserts meaning the text never proved.

Fix: end at the fact. If the significance matters, give it its own sentence with evidence.

### PHR008

**Staccato negation.** Medium.

Matches: "No X. No Y. Just Z." and "Not X. Not Y. Only Z."

Why: ad-copy rhythm that became a generated-text signature.

Fix: one plain sentence.

### PHR009

**Fake-suspense question and reveal.** Low, weak alone.

Matches: a question of five words or fewer followed by its answer in the same paragraph: "The result? A 40% lift." Bold FAQ questions are ignored.

Why: manufactured suspense for an answer the writer already has.

Fix: "The result was a 40% lift."

### PHR010

**One-line closer or dramatic fragment.** Medium.

Matches: "That's the real win.", "That's what matters.", "That distinction matters.", "This shows the importance of", "The message was clear", "It was a lesson in", "nothing more, nothing less", and lowercase fragments with full stops between words ("every. single. day.").

Why: the line tells the reader how to feel about the sentence before it instead of adding to it.

Fix: cut it. Keep a short closing line only when it adds a fact or consequence the paragraph did not show.

### PHR011

**Saying that sounds deep.** Medium.

Matches: "The real question is", "What really matters is", "the heart of the matter", "the deeper issue", "X is the language of Y", "the currency of", "becomes a trap", "not a tool but a mirror", sentence-initial "Fundamentally," and "In reality,".

Why: an ordinary point dressed as a hidden truth or an aphorism. The dressing adds no detail.

Fix: replace the saying with the specific claim.

### PHR012

**Staged run-up before the point.** Medium.

Matches: "Let's break it down", "Let's take a closer look", "Here's what you need to know", "Now let's look at", sentence-initial "Heads up:", "Quick note:", "Real talk:", "Honestly?", "Look,", "The thing is", "Let's be honest", "Let me tell you", "The hard part is", "the part that matters".

Why: announcing the point or staging a moment of candour instead of making the point. "The part" stands in for a thing the text never names. "Honestly" inside an ordinary sentence is fine; the tell is the standalone opener.

Fix: delete the run-up, not just its tone, and name the thing "the part" refers to. A literal part (part two of an upload) is not flagged.

### PHR013

**Arguing with no one.** Medium.

Matches: "This isn't (mainly) about", "I'm not saying", "Don't get me wrong", "This is not to say", "A tempting approach would be", "One might be tempted", "The obvious fix would be", "You might be thinking", "It would be easy to just", sentence-initial "To be clear,", "Some might argue".

Why: an answer to an objection nobody raised, or a rejected option nobody proposed. Usually a leftover from an earlier draft.

Fix: delete the defence and keep any real claim. Keep an objection the text attributes to someone and answers in full.

### PHR014

**Subject-less fragment.** Low, weak alone.

Matches: "No configuration file needed.", "No setup required." at the start of a sentence.

Why: the sentence hides who does what. On its own it's ordinary marketing copy; next to other tells it adds to the pattern.

Fix: "You don't need a configuration file."

### PHR015

**Announces the verdict.** Low, per hit.

Matches: "the answer is simple:", "the implication for businesses is clear:", "the contrast is stark."

Why: 1.9% of 2026 AI texts, 0.2% or less by people.

Fix: say the point. Before: "The implication is clear: customers want choice." After: "Customers want choice."

### PHR016

**A thing that offers, invites or transforms.** Low, per hit.

Matches: "offers a quiet retreat", "offers a glimpse", "invites you to linger", ", turning reading into a game", "lies at the heart of".

Fix: say what a person does or gets. Before: "The deck invites long evenings." After: "You can sit out on the deck until late."

### PHR017

**Phrase readers pin on 2026 assistants.** Low, per hit.

Matches: "load-bearing" (except in building terms), "is worth stating plainly", "the honest answer", "earns its place".

Fix: say why it matters. Before: "This assumption is load-bearing here." After: "If this assumption is wrong, the plan fails."

## Vocabulary (VOC)

### VOC001

**Signature AI vocabulary.** Medium.

Matches: delve, tapestry, testament, realm, embark, intricacies, intricate, garner, "quietly reshaping/redefining/becoming", multifaceted, ever-evolving, beacon, symphony of, labyrinth, interplay, unwavering, bustling, nestled, plethora, myriad, commendable, treasure trove, meticulous, underscore (verb), kaleidoscope. Plus any `extra_words` from your config.

Why: words that appear in generated text many times more often than in human writing from the same period. One is a coincidence. Several are a fingerprint. A capitalised match in the middle of a sentence is a name ("the Kubernetes Enhancements repo") and is skipped; headings are still checked.

Fix: use the plain word (explore, mix, proof, field, start, details, many) or restructure.

### VOC002

**Corporate buzzword.** Low.

Matches: leverage, robust, seamless, streamline, empower, elevate, unlock (the/your/new/growth/value/potential...), unleash, harness, foster, bolster, pivotal, crucial, paramount, comprehensive, transformative, holistic, synergy, cutting-edge, game-changer, groundbreaking, revolutionize, innovative, landscape, vibrant, showcase, boast, facilitate, endeavor, curated, actionable insights, enhance.

Why: these words claim a quality instead of showing it. Low weight per hit, so only density hurts.

Fix: name the action or result. Add real terms of art to `allow_words`.

### VOC003

**Formal transition as a sentence opener.** Low.

Matches: sentences opening with Moreover, Furthermore, Additionally, Notably, Importantly, Ultimately, Indeed, Overall, In essence, Essentially, Crucially, In addition.

Why: essay scaffolding. In most sentences the connection is obvious and the word can go.

Fix: delete it. If a link word is needed, "Also" or "But" usually works.

### VOC004

**Empty intensifier.** Low.

Matches: truly, incredibly, profoundly, undeniably, remarkably, exceptionally, utterly, immensely, tremendously, unquestionably, wholeheartedly.

Fix: delete it, or show the size with a number.

### VOC005

**Wordy phrase with a short equivalent.** Low. Auto-fixable.

| Phrase | Becomes |
|---|---|
| in order to | to |
| due to the fact that | because |
| utilize, utilizes, utilized, utilizing | use, uses, used, using |
| utilization | use |
| at this point in time | now |
| a plethora of, a myriad of, a large number of | many |
| the vast majority of | most |
| for all intents and purposes | in practice |
| in the event that | if |
| prior to | before |
| with regard to | about |
| has/have the ability to, is/are able to | can |
| in close proximity to | near |

### VOC006

**Stacked qualifiers.** Low, weak alone.

Matches: "could potentially", "might possibly", "may arguably", "potentially could", "it could be argued", "in some cases it may".

Why: editing passes stack qualifiers to soften an overstatement until no claim is left. One hedge is honest; two in a row are padding.

Fix: keep the one qualifier the source supports: "may".

### VOC007

**Avoids "is" and "has".** Low.

Matches: "serves as a", "functions as the", "operates as a", "served as LAAA's". The figurative forms ("serves as a testament") belong to `PHR006`.

Why: a longer verb standing in for "is".

Fix: "Gallery 825 is the school's exhibition space."

### VOC008

**Stock literary phrase.** Low.

Matches: "couldn't help but", "a sense of", "the weight of", "a stark reminder", "palpable", "amidst", "camaraderie", "solace".

Why: in a matched corpus, 70% of GPT-4o's blog and news texts had at least one of these, against 2 to 3% of the texts by people.

Fix: say what was seen, heard or felt.

## Punctuation and format (PUN)

### PUN001

**Em dash.** Low per dash. Auto-fixable.

Matches: the em dash character, `&mdash;`, and a spaced en dash or double hyphen used as a dash.

Why: one em dash is punctuation. The habit of using them for every aside is the single most cited sign of generated text. Many writers and editors now avoid them for that reason.

Fix: `unbot fix` picks by context. Paired dashes around an aside become commas. A dash before a short closing phrase becomes a colon. A dash before a clause starting with and/but/which becomes a comma. A dash after a bold label in a list item becomes a colon. A dash between digits becomes a hyphen. Disable the rule if your house style uses em dashes.

### PUN002

**Em dash habit.** Low, once per file. Readers take it as a sign of AI, but in our comparison people used dashes at least as often as models did, so it weighs little.

Fires at 3 or more dashes and 5 or more per 1,000 words.

### PUN003

**Bold-label bullet lists.** Medium, once per file.

Fires when at least 4 list items, and half of all items, open with `**Label:**` or `<strong>Label:</strong>`. Bold link labels (`**[Docs](url)**: ...`) are resource lists and are not counted.

Why: the default generated list format, usually with a label that restates the sentence after it.

Fix: write the items as plain sentences, or move the data into a table.

### PUN004

**Emoji or arrow as a bullet or heading ornament.** Low.

Fix: remove decorative emoji and arrows (→, ▶, ➡) from headings and list markers. Emoji inside a sentence are not flagged.

### PUN005

**Bold overload.** Low, once per file. Fires at 6 or more bold spans and over 1.5 per 100 words.

### PUN006

**Title Case Headings Everywhere.** Low, once per file. Fires when at least 4 headings have 4 or more words and 70% of those use Title Case.

### PUN007

**Exclamation overload.** Low, weak alone, once per file. Fires at 4 or more and over 6 per 1,000 words, in documents of 300+ words.

### PUN008

**Hyphenated pair after the noun.** Low, weak alone. Auto-fixable.

Matches: "is high-quality", "are well-documented", "remains long-term", "was real-time" and similar compounds after a linking verb, at the end of a clause.

Why: compound modifiers take a hyphen before the noun ("a high-quality report") and usually lose it after ("the report is high quality"). Generated text hyphenates them everywhere. Words the dictionary always hyphenates (third-party, time-consuming) are not on the list.

Fix: `unbot fix` replaces the hyphen with a space.

### PUN009

**Bold label repeated by its own sentence.** Low.

Matches: list items like `**Performance:** Performance improved` or `**User Experience:** The user experience is better`.

Why: the label and the first words say the same thing.

Fix: drop the label, or write the list as one sentence.

### PUN010

**Horizontal rule between every section.** Low, once per file. Fires on 3 or more Markdown rules (`---`, `***`) in a file with 3 or more headings, when rules separate most sections. Front matter does not count.

### PUN011

**Mixed straight and curly quotes.** Low, once per file, weak alone. Auto-fixable. Fires on 2 or more curly double quotes and 2 or more straight ones in the same Markdown or text file.

Why: text pasted from a chat window keeps its curly quotes while the rest of the file uses straight ones. One style is fine; the mix is the sign.

Fix: `unbot fix` makes the curly ones straight. If your house style is curly, pass a sample with `--sample`.

## Structure and rhythm (STR)

### STR001

**Rule-of-three habit.** Medium, once per file. Fires when at least 4 sentences, and 20% of all sentences, contain a list of exactly three ("clear, concise, and compelling").

### STR002

**Monotone sentence length.** Medium, once per file. Fires on 20 or more sentences whose lengths vary by less than 35% (coefficient of variation).

Why: human writing is bursty, with short sentences beside long ones. Generated text tends to a steady 15 to 25 words.

### STR003

**Uniform paragraph length.** Low, once per file. Fires on 5 or more paragraphs of 25+ words whose word counts vary by less than 22%.

### STR004

**Hedge stacking.** Low, once per file. Fires on 5 or more hedges (may, might, could, potentially, perhaps, possibly, arguably, somewhat, seemingly, presumably, likely) at over 12 per 1,000 words.

### STR005

**Heading overload.** Low, once per file. Fires on 8 or more headings with fewer than 30 words of body per heading.

### STR006

**Transition-word scaffolding.** Medium, once per file. Fires when 3 or more sentences, and 10% of all sentences, open with a `VOC003` transition.

### STR007

**Repeated sentence openings.** Low, weak alone. Fires on three sentences in a row, in one paragraph, that start with the same word ("She noted... She noted... She filed..."). Articles do not count.

Fix: merge the sentences, or start one with the action. A deliberate triple ("She came. She saw. She conquered.") can be suppressed in place.

### STR008

**Heading echoed by a one-line paragraph.** Low. Fires when a heading is followed by a one-sentence paragraph of five words or fewer ("## Performance" then "Speed matters.") and then the real content. Lines with links or code are ignored.

Fix: delete the echo and start with the content.

### STR009

**Same closing line repeated.** Medium, once per file. Fires when the same short paragraph (12 words or fewer, plain prose) appears two or more times, the "That is the real win." after every section. Table rows and link lines are ignored.

### STR010

**Trailing ", ...ing" habit.** Medium, per file, 300 words or more.

Fires when at least four clauses end in ", making it easier", ", allowing teams to" or similar, at 8 or more per 1,000 words.

Why: it's the clearest grammatical difference between people and assistants. In the matched corpus it fires on 61% of GPT-4o texts and 4% of texts by people.

Fix: give the clause its own sentence with a subject, write "because", or cut it.

### STR011

**Uplifting last line.** Low, per file, 150 words or more.

Fires when the last sentence reaches for the future, a journey, a legacy, hope, a promise or possibilities.

Why: 39% of GPT-4o's blog and news texts end this way, against 2% by people.

Fix: stop on the last fact, or say what the reader should do next.

### STR012

**Assistant connectives.** Low, per file, 150 words or more.

Fires when "rather than", "ultimately", "increasingly", "remains a", "at its best" and "both X and Y" turn up at least three times and seven or more times per 1,000 words.

Fix: use "but", "so" and "is", or cut the clause.

## Hype and vagueness (HYP)

### HYP001

**Hype adjective.** Low.

Matches: unparalleled, unprecedented, world-class, best-in-class, state-of-the-art, next-generation, next-level, revolutionary, mind-blowing, jaw-dropping, supercharge, skyrocket, effortless, unmatched, unrivaled, top-notch, must-have, like never before, second to none, "10x your".

Fix: replace with the measurable claim.

### HYP002

**Unsourced appeal to authority.** Low.

Matches: "experts say", "studies show", "research suggests", "many people believe", "analysts agree" and similar, when the same sentence has no number, link or year.

Fix: name and link the source, or cut the claim.

### HYP003

**Vague superlative.** Low.

Matches: "one of the best/most/leading/top", "industry-leading", "market-leading", "a leading provider".

Fix: give the rank, the number or the customer.

### HYP004

**Inflated significance.** Medium.

Matches: "marking a pivotal moment", "a watershed moment", "reflects a broader trend", "an enduring legacy", "left an indelible mark", "setting the stage for", "Despite these challenges", "continues to thrive", "Exciting times lie ahead", "The future looks bright", "a step in the right direction", "a new chapter", "shaping the future of", and stock headings like "Challenges and Legacy" and "Future Outlook".

Why: an ordinary fact said to mark a change, prove a legacy or promise a future. The fact underneath is usually fine.

Fix: keep the fact and drop the significance. End on the last concrete fact.

### HYP005

**Brochure language.** Low.

Matches: breathtaking, must-visit, must-see, stunning, renowned, picturesque, hidden gem, awe-inspiring, unforgettable, "rich cultural heritage", "natural beauty", "commitment to excellence".

Why: ad copy for places, products and organisations.

Fix: say what the thing is and where it is.

### HYP006

**Name-dropping as proof.** Low.

Matches: "featured in / cited in / profiled in" followed by a list of three or more outlets, "a strong social media presence", "industry reports suggest", "observers have noted", "several publications", "widely regarded as".

Why: a list of famous names stands in for what any of them said.

Fix: name one source and what it said, or cut the list.

### HYP007

**Vague connection.** Low, weak alone.

Matches: "was associated with the leadership of", "is affiliated with the development of", "in connection with the celebrations".

Why: hides whether the person founded, ran or advised the thing.

Fix: name the relationship if you know it; keep the vague wording if you don't.

---

## Coverage of Wikipedia's "Signs of AI writing"

Wikipedia's [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) is the best public catalogue of these patterns. [blader/humanizer](https://github.com/blader/humanizer) groups it into 26 patterns ordered by strength. This is where each one lives in unbot.

| # | Pattern | unbot rules |
|---:|---|---|
| 1 | Not X but Y | `PHR001` |
| 2 | One-line closers and dramatic fragments | `PHR010`, `PHR008`, `PHR005`, `STR009` |
| 3 | Sayings that sound deep | `PHR011`, `PHR006` ("at its core") |
| 4 | Staged run-up before the point | `PHR012`, `PHR003`, `PHR005` |
| 5 | Arguing with no one | `PHR013` |
| 6 | Forced triads | `STR001` |
| 7 | Repeated sentence openings | `STR007` |
| 8 | Dashes as the universal connector | `PUN001`, `PUN002` (and `--sample`) |
| 9 | Stacked qualifiers | `VOC006`, `STR004` |
| 10 | Hyphenated pairs everywhere | `PUN008` |
| 11 | Passive voice and missing subjects | `PHR014` (subject-less fragments only) |
| 12 | Overused AI words | `VOC001`, `VOC002`, `VOC003` |
| 13 | Inflated significance | `HYP004`, `PHR006`, `PHR007`, `PHR004` |
| 14 | Vague connection or association | `HYP007` |
| 15 | Shallow -ing phrases | `PHR007` |
| 16 | Sales language | `HYP005`, `HYP001` |
| 17 | Borrowed authority | `HYP002`, `HYP006` |
| 18 | Avoiding is, are and has | `VOC007`, `VOC002` (boasts) |
| 19 | Bold as decoration | `PUN003`, `PUN005`, `PUN009` |
| 20 | Decorative headings | `PUN006`, `PUN004`, `PUN010` |
| 21 | Curly quotation marks | `PUN011` (when mixed with straight ones) |
| 22 | Chatbot residue | `RES001`, `RES007`, `RES002` |
| 23 | Knowledge-limit disclaimers and guesses | `RES005`, `RES001` |
| 24 | A heading repeated in the first sentence | `STR008` |
| 25 | Writing about the document | `RES006`, `RES004` |
| 26 | Re-explaining what the reader knows | The skill's rewrite pass (step 3, rule 7). A script can't see the conversation a reply belongs to. |

Five rules go beyond that list. `RES008` (invisible characters) follows [aihxp/humanizer](https://github.com/aihxp/humanizer)'s text-hygiene notes, and `RES009` a pattern in [Aboudjem/humanizer-skill](https://github.com/Aboudjem/humanizer-skill). `VOC008`, `STR010` and `STR011` come from comparing texts by people with AI texts; see `human-writing.md`. `PHR015`, `PHR016`, `PHR017` and `STR012` come from texts by 2026 models; see `style.md`.

General passive voice is left to the rewrite pass: a regex can't tell "the results are preserved automatically" from a passive sentence that is the clearest way to say something.
