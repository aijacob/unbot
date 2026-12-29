<!-- unbot-disable-file: the draft is quoted on purpose -->
# A rebuild from start to finish

The draft is an ordinary product announcement from an assistant. It has no stock phrase that unbot 1.2 knew, so 1.2 scored it 100/A. Two open detectors score it 100% AI, and any reader can hear it.

## The draft

> Managing invoices as a freelancer can quickly become overwhelming, especially when juggling multiple clients across different time zones. That's why we built Tally, a lightweight invoicing app designed to simplify the entire process from creation to payment.
>
> With Tally, you can create an invoice in under a minute, send it directly to your client, and track its status in real time. Automatic reminders go out 3, 7 and 14 days after the due date, ensuring that late payments never slip through the cracks while preserving the client relationships you've worked hard to build. The app supports 12 currencies, making it easier to work with clients around the world.
>
> Tally is free for up to 5 invoices a month, with a paid plan at $8 for those who need more. Whether you're just starting out or running an established practice, Tally gives you the clarity and confidence to focus on the work that matters most. We're currently in beta, and iOS support may arrive in March.

`style` puts it at 99: most sentences close to 20 words and none past 30, "whether you're X or Y", ", ensuring that", ", making it easier to".

## The notes

`notes` prints the facts and limits. The points are filled in by hand, in plain words:

1. Freelancers, invoices. Point: nothing here yet. The real point is in passage 2.
2. Point: it chases late payers for you, so you don't have to. Reminders at 3, 7 and 14 days after the due date. Invoice takes under a minute. You send it from the app and see its status. 12 currencies.
3. Point: 5 a month free, $8 for more. Beta. iOS *may* come in March. (The "whether you're" sentence has no point. It goes.)

## What changed before a word was written

- The reminders are the reason anyone would want this, and the draft buried them in the fourth sentence. They go first.
- The opening line is about "managing invoices". Nobody lies awake over that. They do put off asking a client for money, and the draft half says so ("preserving the client relationships").
- One sentence had no fact in it, so there's nothing to rewrite.

## The rewrite

> If you freelance you've probably had a client who just doesn't pay, and you've had to decide how many times you can ask before it gets awkward. Tally asks for you. It's an invoicing app, and it sends a reminder 3 days after the due date, then again after 7 and 14 if they still haven't paid.
>
> It takes less than a minute to make an invoice, and you send it from the app and can see what's happened to it. You can bill in 12 currencies (handy if some of your clients are abroad).
>
> You get 5 invoices a month for free, and if you send more than that it's $8. We're still in beta. There's no iOS app yet but there may be one in March.

```text
Style      99 (assistant)  ->  17 (people)
Wording    2% of the rewrite is still the draft's phrasing
Facts      kept 8 of 8
```

The two detectors went from 100% and 100% to 5% and 2%.

## The check that a script can't do

Read each sentence and find it in the notes. "Most people have their first invoice out before lunch" would fit the second paragraph nicely, and nobody said it, so it can't go in. "May" is still "may". "If they still haven't paid" is what a reminder means, so it can stay.

## The same draft, edited instead

> Managing invoices as a freelancer gets overwhelming when you have several clients in different time zones. We built Tally, a lightweight invoicing app, to simplify the process from creation to payment.

Every phrase is better than it was, and it still sounds like a bot, because the order, the rhythm and the distance from the reader haven't moved. That is what rebuilding is for.
