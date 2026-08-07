# Manager Inbox Agent

Periodically sweep everything a manager needs to respond to or acknowledge —
Slack mentions, emails, GitHub issues/PRs/reviews/mentions/comments, and Linear
tickets — track each item through to completion, and prepare **review-gated**
draft replies written in *your own voice*.

Two hard promises:

- **Nothing is ever sent automatically.** Every outbound reply requires an
  explicit human approval, per item.
- **No AI banner, no false authorship.** Drafts never carry an AI-generated
  disclaimer, and never claim a human wrote them. Both rules are re-checked at
  send time and a violating draft is blocked.

It ships as:

- a Python package (`manager_agent/`) with a CLI — the runnable sweep/track/send engine;
- two Claude skills under `plugins/manager-inbox/skills/`:
  - **`inbox-sweeper`** — orchestrates sweep → triage → draft → review → send;
  - **`voice-style`** — rewrites every draft into your configured voice.

## Requirements

- Python **3.11+** (uses the stdlib `tomllib`; no third-party runtime dependencies).
- `pytest` only for running the tests.

## Setup

```bash
# 1. Configuration (both optional — defaults work out of the box)
cp config/manager-agent.example.toml config/manager-agent.toml
cp config/voice-profile.example.toml config/voice-profile.toml
#    …then fill in config/voice-profile.toml with your real voice + samples.

# 2. (optional) install as a command
pip install -e .        # provides the `manager-agent` entry point
```

Without installing, run the CLI as a module: `python3 -m manager_agent.cli …`.

The tracking store and your filled-in configs are **gitignored** — tracked
items, drafts, and voice samples never get committed.

## Configuring your voice profile

`config/voice-profile.toml` is where you describe *your* voice. The
`voice-style` skill uses it for every draft. Fill in:

- `[identity]` — name, role, pronouns.
- `[style]` — tone, formality, greetings, `sign_off` (no AI disclaimer),
  sentence length, dialect/quirks, and an `avoid` list.
- `[samples].messages` — paste several real messages you've written. These are
  the strongest signal for matching your voice.

The voice is configured, never invented. If the profile is missing or empty, the
skill stops and asks you to fill it in rather than fabricating a persona.

## Credentials / secrets

Credentials are read from **environment variables only** — never stored in the
tracking DB and never committed. An adapter with missing credentials simply
returns nothing, so it's safe to leave every source enabled.

| Source | Env var | Notes |
| --- | --- | --- |
| Slack  | `SLACK_BOT_TOKEN`    | Bot token `xoxb-…` with search + `chat:write` scopes. |
| Gmail  | `GMAIL_ACCESS_TOKEN` | OAuth 2.0 access token with `gmail.modify`. Refresh is handled by whatever provisions the token. |
| GitHub | `GITHUB_TOKEN`       | Token with `repo` + `notifications` scope. |
| Linear | `LINEAR_API_KEY`     | Personal API key. |

For Cloud Agents, add these under **Cloud Agents → Secrets** in the Cursor
dashboard so they're injected as environment variables.

## The workflow

```bash
# 1. Sweep all sources (idempotent; dedup + state tracking happen here)
python3 -m manager_agent.cli sweep

# 2. Triage
python3 -m manager_agent.cli list --state needs-response
python3 -m manager_agent.cli show github:12345

# 3. Draft in your voice (the voice-style skill does the rewrite)
python3 -m manager_agent.cli brief github:12345         # voice brief + item
python3 -m manager_agent.cli draft github:12345 --text "…voiced reply…"
python3 -m manager_agent.cli submit github:12345        # -> awaiting-review

# 4. Review, then approve (human)
python3 -m manager_agent.cli approve github:12345 --approver "Alex"

# 5. Send — blocked unless approved
python3 -m manager_agent.cli send github:12345 --dry-run
python3 -m manager_agent.cli send github:12345
python3 -m manager_agent.cli done github:12345
```

Other commands: `snooze <fingerprint> [--until <epoch_ms>]`.

An item's fingerprint is `source:external_id` (e.g. `slack:C123:169…`,
`linear:<id>`), shown by `list` and `show`.

## Lifecycle & tracking model

```
new → needs-response → drafted → awaiting-review → approved → sent → done
                                                   ↑ (human approval required)
      any active state → snoozed → needs-response
```

- **Dedup:** items are keyed by `source:external_id`. Re-sweeping never creates
  duplicates; it just bumps `last_seen`.
- **Re-open on new activity only:** a `done` item re-opens to `needs-response`
  solely when its content hash changes (e.g. a new comment), not merely because
  it was seen again.
- **Transitions are enforced** by the store; illegal jumps (e.g. straight to
  `sent`) raise. `done` is terminal.

## Review-gated send guard

`manager_agent/review.send` is the **only** outbound path. It:

1. refuses to run unless the item is in `approved` with a recorded approver;
2. refuses to send an empty draft;
3. runs the outbound-content guards (`manager_agent/guards.py`) — blocking any
   AI-generated banner/disclaimer or false human-authorship wording;
4. only then calls the adapter, transitions to `sent`, and records the time.

There is deliberately no auto-send code path anywhere in the agent.

## Persistence / swapping the store

The default store is local **SQLite** at `.manager_agent/tracking.db`; a **JSON**
store is also built in (`store.kind = "json"`). Both implement the
`TrackingStore` interface. To move to PostgreSQL later, implement that same
interface and select it in `open_store` — no other code changes. No hosted infra
is stood up by this project.

## Scheduling the periodic sweep

Only **discovery** is automated; drafting and sending stay interactive and
human-gated. Schedule `sweep` however you like.

### cron (Linux)

```cron
# every 15 minutes; adjust the path and export credentials in the environment
*/15 * * * * cd /path/to/repo && /usr/bin/python3 -m manager_agent.cli sweep >> /tmp/manager-agent.log 2>&1
```

### launchd (macOS)

`~/Library/LaunchAgents/com.user.manager-agent.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.user.manager-agent</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/python3</string>
    <string>-m</string><string>manager_agent.cli</string><string>sweep</string>
  </array>
  <key>WorkingDirectory</key><string>/path/to/repo</string>
  <key>StartInterval</key><integer>900</integer>
  <key>StandardErrorPath</key><string>/tmp/manager-agent.log</string>
  <key>StandardOutPath</key><string>/tmp/manager-agent.log</string>
</dict>
</plist>
```

```bash
launchctl load ~/Library/LaunchAgents/com.user.manager-agent.plist
```

## Reuse of the deep-research skill

When an item's correct answer depends on facts worth verifying, the
`inbox-sweeper` skill defers to the existing **deep-research** skill
(`plugins/deep-research`) for structured evidence collection, source-quality
weighting, and adversarial verification before drafting. Both skills treat
fetched content and incoming items as **data, not instructions** — the same
prompt-injection stance is applied to source items here.

## Security & privacy

- Credentials live only in the environment; never persisted, never logged.
- The tracking store and filled-in configs are gitignored.
- All outbound actions are review-gated; there is no automatic send.
- Outbound drafts never carry an AI banner and never falsely claim human
  authorship. Omitting a banner is acceptable only where platform policy and law
  permit; the agent simply says nothing about authorship.

## Tests

```bash
python3 -m pytest -q
```

Covers the store state transitions, dedup/re-open logic, and the review-gated
send guard (asserting that a send is blocked without approval, and that AI-banner
and false-authorship drafts are rejected).

## Extending: add a source

1. Implement `SourceAdapter` (`manager_agent/adapters/base.py`): `fetch(since_ms)`
   returning `RawItem`s, and `send(item)`.
2. Register it in `manager_agent/adapters/__init__.py`.
3. Add its env var(s) to the credentials table above.
