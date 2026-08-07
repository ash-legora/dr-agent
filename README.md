# dr-agent — Deep Research for Claude Code

A Claude Code plugin that turns any question into a **fast, thorough, fully-cited research
report** — and always shows its work. It decomposes the question, fans out parallel search
subagents, cross-checks and adversarially verifies the load-bearing claims, then synthesizes
a conclusion with a complete **Research Trace** of every step taken to reach it.

## What makes it different

- **Parallel by default** — N sub-questions are researched concurrently, so deep research
  finishes in roughly one agent's wall-clock instead of N.
- **Adversarial verification** — the claims your conclusion depends on are handed to a
  skeptic agent prompted to *refute* them. Only survivors make the report.
- **Shows every step** — the output includes an auditable trace: sub-questions, searches
  run, sources read (with quality tiers), verification verdicts (including refuted claims),
  and any coverage deliberately cut.
- **Honest confidence** — single-source and contested claims are flagged; nothing gets
  rounded up to certainty.

## Install

```
/plugin marketplace add ash-legora/dr-agent
/plugin install deep-research@dr-agent
```

## Use

Just ask, e.g.:

- "Do deep research on the best approach to X."
- "Investigate Y thoroughly and give me a cited report."
- "Fact-check this claim: …"

The skill activates automatically on research-style requests. For a quick single fact it
stays out of the way; reserve it for questions worth multiple sources and verification.

## How it works

| Step | What happens |
|------|--------------|
| 0 | Scope — clarify the question if underspecified; open the Research Trace |
| 1 | Decompose into 3–7 independent sub-questions |
| 2 | Fan out one parallel search subagent per sub-question |
| 3 | Cross-check, dedupe, and weight findings by source quality |
| 4 | Adversarially verify the load-bearing claims with skeptic agents |
| 5 | Synthesize a cited report with the full Research Trace |

## Layout

```
dr-agent/
├── .claude-plugin/marketplace.json     # makes the repo installable as a marketplace
└── plugins/deep-research/
    ├── .claude-plugin/plugin.json
    └── skills/dr-agent/
        ├── SKILL.md                    # orchestration logic
        └── references/                 # search strategy, subagent contract, verification, report format
```

## Also in this repo: manager-inbox

A second plugin, **manager-inbox**, periodically sweeps Slack, Gmail, GitHub
(issues/PRs/reviews/mentions/comments), and Linear for anything a manager needs
to respond to or acknowledge, tracks each item through to completion, and drafts
**review-gated** replies in the user's own voice (via a configurable `voice-style`
skill). It never sends without explicit approval and never adds an AI-generated
banner. See [`docs/manager-agent.md`](docs/manager-agent.md).

## License

MIT
