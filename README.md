# Builders Tools

Practical, platform-independent skills for people who want to get more out of AI agents than one-off conversations.

These skills turn repeatable work into reusable, evidence-driven workflows. Each is self-contained, with clear inputs, decision rules, safety boundaries and useful outputs. Bring your own model, agent harness, tools and project context.

## Skills

| Skill | What it does |
| --- | --- |
| [Product Runbook](skills/product-runbook/SKILL.md) | Launch and improve a site, app, API or agent product with reusable development, QA, privacy, release, and coordination gates. |
| [Operating Cadence](skills/operating-cadence/SKILL.md) | Establish an AI-native operating rhythm: daily reliability, daily product and growth, and a read-only weekly CEO briefing. |
| [Agent Traces](skills/agent-traces/SKILL.md) | Capture AI agent sessions through OpenTelemetry and a private local archive, so you can compare tools on evidence. |

## Product Runbook

Start every new product with a shared standard instead of rediscovering launch problems.

- [Agent skill](skills/product-runbook/SKILL.md): the portable workflow and self-contained references.
- [New project template](templates/new-project/README.md): repository-local AGENTS.md, harness pointers, project profile, handoff, objectives, experiments, release checklist, issue/PR templates, and a coordination check.
- [Full runbook](templates/new-project/RUNBOOK.md): UX, data integrity, privacy, search/AEO, rich sharing previews, agent integration, tests, deploy verification, and ongoing learning.

From a trusted, reviewed checkout (Node.js 24), create or update a project without overwriting existing files:

```sh
node scripts/bootstrap.mjs --target /path/to/project --dry-run
node scripts/bootstrap.mjs --target /path/to/project
```

Fill in the project's configuration; add application-specific CI, branch protection and authorized deployment. For agents that don't auto-load repository instructions, explicitly ask them to read the root AGENTS.md and applicable RUNBOOK.md sections.

### Maintain the canonical source

Edit the generalized policy and starter files in `templates/new-project/`; bump VERSION for policy changes and regenerate the skill's reference copies with `node scripts/sync-runbook.mjs --write`. CI checks generated reference parity and the scripts. Use a reviewed PR to refresh any generated GitHub template from the new canonical release:

```sh
node scripts/sync-template.mjs --target /path/to/generated-template --previous /path/to/prior-release/templates/new-project
node scripts/sync-template.mjs --target /path/to/generated-template --previous /path/to/prior-release/templates/new-project --apply
```

The sync tool refuses unknown or locally modified files, reports the exact plan, and never contacts a remote. Review and commit the generated changes separately. Do not use mirror sync on a real product repo. Use bootstrap or reviewed merges instead. Never include confidential incident evidence or project-specific data in this public repository.

## Operating Cadence

Set up an operating routine for a software product, then run the relevant lane on demand or through a scheduler supported by your agent host.

- **Daily reliability:** inspect CI, deployments, operational signals and critical flows; verify regressions before acting.
- **Daily product and growth:** rotate through customer journeys, discovery, aggregate product metrics and experiments.
- **Weekly CEO briefing:** compare the last seven complete days with the preceding seven; separate verified releases from merged changes, actual adoption from synthetic checks, and rank the next three moves.

Start read-only. Explicitly authorize narrowly scoped daily fixes only where appropriate, with existing branch protections, review, testing and release procedures. Weekly reviews remain read-only. Clean checks stay quiet when the host supports exception-only delivery.

Inspired by Elad Gil's [AI 10X in 2027](https://blog.eladgil.com/p/ai-10x-in-2027), especially his discussion of AI-native teams, process redesign and evaluations. The operating cadence is an original implementation of those ideas, not a method prescribed by Gil or an endorsement.

## Agent Traces

See what your AI subscriptions actually do for you. Covers Claude Code, Codex, Gemini CLI and Antigravity, plus Claude, ChatGPT and Gemini account exports.

- [Archive script](skills/agent-traces/scripts/collect_traces.py): copies local transcripts, Codex cloud task results and downloaded exports into one private folder. Python 3.8+, no dependencies, no uploads.
- [OpenTelemetry setup](skills/agent-traces/references/otel.md): settings for each tool and two ready collector configs, local-only and forwarding. Prompt logging is on by default, with an opt-out for each tool.

```sh
python3 skills/agent-traces/scripts/collect_traces.py --dry-run
```

The script archives; it doesn't send OpenTelemetry. Most cloud transcripts still need a manual step. Never commit captured traces.

## Use a skill

Clone this repository or obtain the individual skill folder. Copy the entire folder, including its references, into your agent host's supported skills directory or import it using that host's instructions. The `SKILL.md` format is the portable entry point; optional host-specific metadata is not required by other hosts.

Try:

- "Use Product Runbook to initialize this app, including QA, share previews, discovery and the release process."

- "Use Operating Cadence to set up daily reliability and product checks and a weekly CEO briefing for this project. Start read-only."
- "Run the reliability lane. Report only new material issues or verified fixes."
- "Use Agent Traces to set up private trace capture for my AI coding tools. Show me each settings change first."
- "Give me the weekly CEO briefing. Compare the last seven complete local days with the previous seven."

Installing a skill does not create recurring tasks, provide credentials, grant access or authorize production changes. Configure any scheduler and permissions separately. Keep private project profiles, secrets and customer records out of this public repository.
