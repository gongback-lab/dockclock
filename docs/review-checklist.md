# Submission self-review (2 passes)

Entry: **Sentry Agent Tracing Challenge** — DEV post
`https://dev.to/gongback-lab/sentry-showed-zero-tool-errors-my-audit-agent-approved-a-1835-overcharge-3gnl`
(article id 5360517, published 2026-12-25 01:58 KST; deadline 2026-12-28 16:59 KST = Dec 27 11:59 PM PST)

## Pass 1 — before publishing (draft preview, local checks)

| Rule / requirement | Check | Result |
|---|---|---|
| Required tag `#sentrychallenge` | DEV tags: `sentrychallenge`, `ai`, `observability`, `python` | ✅ |
| Submission coverage | agent setup · performance (latency, tokens, cost) · what went wrong · how fixed · Sentry screenshots · demo · Bonus | ✅ |
| One entry per participant | `dev.to/api/articles?username=gongback-lab` → 1 article | ✅ |
| English | full post in English (Korean only as quoted gate-note text) | ✅ |
| Traces + screenshots from Sentry | 15 screenshots embedded, all `raw.githubusercontent.com/gongback-lab/dockclock/...` → HTTP 200 | ✅ |
| Demo | https://gongback-lab.github.io/dockclock/ → 200, `data.js` 200, renders with no JS error (Playwright check) | ✅ |
| Code public | https://github.com/gongback-lab/dockclock (public, MIT, tags before-1.0.0 / after-2.0.0) | ✅ |
| Secrets | grep `AIza`, `SENTRY_DSN=`, `ingest.us.sentry.io`, `api-key` in post/repo → 0 hits; `.env` git-ignored | ✅ |
| No internal traces | grep `pickle` in post, repo, screenshots filenames → 0 hits; image PNG metadata stripped (PIL re-save, `info == {}`) | ✅ |
| Login instructions for judges | demo needs no login; repo setup commands given in "Demo" section | ✅ |

## Pass 2 — after publishing (live page)

| Check | Result |
|---|---|
| Live URL 200, title correct | ✅ `Sentry showed zero tool errors. My audit agent approved a $1,835 overcharge.` |
| `#sentrychallenge` tag link on page | ✅ `/t/sentrychallenge` + "Sentry Agent Tracing Challenge Submission" context note |
| Listed on https://dev.to/t/sentrychallenge | ✅ (slug present 6× on tag page) |
| Cover image | ✅ 1000×420 cover uploaded; `og:image` set |
| Images inside post | ✅ 15 images rehosted by DEV (`media2.dev.to` proxy), none broken |
| Code blocks / tables | ✅ 4 `<pre>` blocks, 10 `<h2>`, 12 `<h3>`, tables rendered |
| Demo link live | ✅ https://gongback-lab.github.io/dockclock/ |
| Secrets / internal names on live page | ✅ 0 hits (`AIza`, `ingest.us.sentry.io`, `pickle`) |
| Numbers consistent with Sentry | ✅ tokens 245,280 → 57,825; LLM calls 41 → 22; cost $0.0445 → $0.0243; tool error spans 0 → 1; 0/3 → 3/3 invoices (see `runs/sentry_summary.json`, `runs/*/score.json`) |

## Ledger / board

- `mini-apps/contest-board/applied.json`: +1 entry `sentry-agent-tracing-challenge-2026` (track `hackathon`, status `submitted`), backup `applied.json.bak-2026-12-25-sentry`
- records 2,449 → **2,450**, expanded total 2,625 → **2,626** (cancelled excluded), hackathons 12 → 13
- board rebuilt (`ledger.py`, `build.py`) and published with `mini-app update a0224a40-…`; `mini-app pull` SHA-256 equals local `index.html` (`e10522de04c774b09f92c77c2efbab2b1e1fa92e1e3a15256c472e800f706667`)
