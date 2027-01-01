# Reply review bench

Live: https://reply-review-bench.vercel.app

A tool for checking AI-written customer support replies before customers see them. Highlight mistakes, score each reply on eight criteria, then decide whether to send, edit or reject it.

![The review screen](review-screen.webp)

## What it does

- Shows a ticket, the policy that applies to it, and up to three AI replies with their source hidden
- Tags mistakes: unsupported claim, contradicts policy, misread the question, unsafe request, poor tone, mistranslation
- Scores accuracy, completeness, logic, instructions, clarity, tone, safety and language from 1 to 5
- Includes 18 practice replies in English and Yoruba, 12 of them with mistakes planted on purpose
- Compares prompts or models, and compares your scores with a second reviewer's
- Imports your own tickets from CSV, and exports to CSV or Label Studio JSON

Everything you enter stays in your browser. There is no server and no account.

The sample company, tickets and replies are invented. See [the case study](case-study.html) for the thinking behind it.

## Run it

There is no build step. Serve the folder and open it in a browser:

```
npx serve .
```

Highlighting works best with a mouse.

## Built with

| Library | Used for | Licence |
| --- | --- | --- |
| [Label Studio Frontend 1.4.0](https://github.com/HumanSignal/label-studio-frontend) | Highlighting, ratings, required fields | Apache-2.0 |
| [Chart.js 4.6.3](https://github.com/chartjs/Chart.js) | Results charts | MIT |
| [Papa Parse 5.7.2](https://github.com/mholt/PapaParse) | CSV import and export | MIT |
| [simple-statistics 8.0.0](https://github.com/simple-statistics/simple-statistics) | Averages and shuffling | ISC |

The libraries load from cdn.jsdelivr.net. If one fails to load, the page says which and stops.

Built with AI assistance: Claude wrote the code and the sample content.
