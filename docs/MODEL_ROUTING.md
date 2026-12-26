# Model routing for engines and slips (2026-12-21)

Rico sent screenshots of a Google AI answer on which Claude model to run for each job. This file checks those
claims against Anthropic's docs, says where the repo actually calls a model, and sets the routing.
Config: `config/model_routing.json`. Loader and cost helper: `tools/model_routing.py`.

## 1. The screenshot claims, checked (platform.claude.com pricing page, 2026-12-21)
| Claim | Verdict |
|---|---|
| Opus 5.5 `claude-opus-5-5` for building engines, effort high | Right. Opus 5.5 is $4 / $20 per million tokens. Its effort **defaults to medium**, so "high" must be set explicitly. |
| Sonnet 5.5 `claude-sonnet-5-5`, $2 / $10, "half the price of Opus" | Right. Cache reads $0.10. Effort defaults to high. |
| Haiku 5.5 `claude-haiku-5-5`, $0.10 / $0.50, cache reads $0.01 | Right for prompts up to 100,000 tokens. **Above 100K the whole request costs 5x** ($0.50 / $2.50). The screenshot leaves this out. |
| Fable 5.2 `claude-fable-5-2`, $8 / $40, for the hardest problems | Right. Start at effort high; it costs 2x Opus. |
| Batch API on Opus 5.5 = 50% off, $2 / $10 | Right. The discount stacks with caching. |
| Prompt caching cuts cost "80-90%" | Only on the cached part of the prompt. Cache reads are 0.05x input on Opus/Sonnet 5.5 and 0.1x on Haiku. The total saving depends on how much of each request is the same static prefix. |
| Keep math in Python, judgment in Claude | Right, and already how this repo works. |
| 2+2+2 / 2+2+1 pods are "one of the strongest structural ways" | **Not supported by our data.** Tested in `research/slip_pods_2026-12-21`: the shared-sim joint chance tied independence, and pods did not beat the current generator at the same price. Kept as an option. |
| WNBA routing | Out of scope: this repo is NFL only. |

## 2. Where the repo and Render actually call a model (checked 2026-12-21)
- **No Claude API call anywhere** in this repo, its GitHub Actions or its Render jobs. All engine, pricing and slip
  work is Python. Claude does the work through Claude Code sessions in this project (the threads), which is the
  `engine_build` route.
- `engines/film_providers.py`: Gemini video watch (`GEMINI_VIDEO_MODEL`, default `gemini-2.5-flash`), run by the
  GitHub Actions final-watch workflow. Pending: `GEMINI_API_KEY` is not configured.
- `engines/film_watch.py`: xAI frames (`FILM_WATCH_MODEL`, default `grok-4.6`), run from `tools/run_learning_cycle.py`,
  which the Render cron `nfl-autonomous-learning-research` (daily 12:00 UTC, branch main) calls. Needs `XAI_API_KEY`.
- Render cron `nfl-postinactive-prop-capture` (every 15 min) runs `tools.capture_postinactive_props`: pandas only.
- Not checked: the `sports-leader-mcp` and `sportsbook-odds-bridge` Render services live in other repositories.

## 3. Routing
| Job | Model | Effort | Notes |
|---|---|---|---|
| Engines, backtests, slip code (Claude Code threads) | Opus 5.5 | high | xhigh for long multi-file work |
| One hard statistical problem Opus failed on our evals | Fable 5.2 | high | escalation only |
| Pre-lock slip assembly, news synthesis over Python output | Sonnet 5.5 | high | never prices a leg in text |
| Injury reports, inactives, beat writers -> JSON | Haiku 5.5 | low | under 100K tokens; structured outputs |
| Post-slate miss audit | Opus 5.5 | high | Message Batches API (50% off) |

For any future API job: static rules first with `cache_control`, volatile data after; on Opus/Sonnet 5.5 send
server-side `fallbacks: "default"` and check `stop_reason` before reading content; no forced `tool_choice`, no
sampling parameters, no prefill. `tests/test_model_routing.py` fails if a new Claude API call appears outside the router.
