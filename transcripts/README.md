# Transcripts — the complete record of the live demo

This folder is the **raw, unedited record** of the autonomous research run that produced
everything else in this repository. It is what makes the demo verifiable: you can read exactly
what the agent (and its sub-agents) thought, searched, ran, got wrong, and corrected.

> **One edit only:** the two personal email addresses that appeared in the run
> (`joshspeagle@gmail.com`, `jspeagle@utoronto.ca`) were replaced with `redacted@example.com`
> before publishing. Nothing else was altered — including the mistakes and their corrections.

## Format

Files are [JSON Lines](https://jsonlines.org/) (`.jsonl`): one JSON object per line, in
chronological order. Each line is a message or event (user turn, assistant turn with reasoning
and tool calls, tool results, etc.). To browse:

```bash
# pretty-print the first few events of the main session
head -n 5 transcripts/main-session.jsonl | python3 -m json.tool

# extract just the human-readable assistant text from a transcript
python3 - <<'PY'
import json
for ln in open("transcripts/main-session.jsonl"):
    o = json.loads(ln)
    if o.get("type") == "assistant":
        for b in o.get("message", {}).get("content", []):
            if isinstance(b, dict) and b.get("type") == "text":
                print(b["text"], "\n---")
PY
```

## Contents

| Path | What it is |
|---|---|
| `main-session.jsonl` | The main agent's full conversation (≈5 MB): the entire project from research question to compiled paper, including every tool call, file edit, and the running narration. |
| `workflows/01-literature-scan/` | The **literature-scan** workflow (`cp-lit-scan`): 13 sub-agents that searched arXiv across the online/adaptive conformal-prediction frontier, synthesized candidate research questions, and adversarially checked their novelty. Plus `journal.jsonl` (orchestration log) and `workflow-script.js` (the orchestration code). |
| `workflows/02-theory-verification/` | The **theory-verification** workflow (`verify-theory`): 6 sub-agents that each tried to *refute* a theorem (T1–T4) analytically and with numerical probes. This pass caught two over-claims (T3's "super-polynomial" chatter rate and T4's "Θ(V) product") and forced their correction. |
| `workflows/03-paper-review/` | The **paper-review** workflow (`review-paper`): 5 sub-agents that cross-checked the final draft (claims-vs-numbers, theory honesty, fair positioning, consistency). This pass caught residual prose over-claims that were then fixed. |

Sub-agent files are named `agent-<id>.jsonl` by their internal run IDs; within each workflow
they correspond to the parallel "lenses"/subtopics described in the workflow script and in the
main session. `journal.jsonl` records the deterministic orchestration (which agent ran when,
with what result).

## How this maps to the rest of the repo

- The research question chosen here → `docs/specs/2026-05-31-stable-online-cp-design.md`
- The theorems developed and *corrected* here → `docs/theory.md`
- The methods/experiments written and verified here → `src/`, `tests/`, `scripts/`, `results/`
- The paper written, reviewed, and fixed here → `paper/main.pdf`

See the top-level [`README.md`](../README.md) for the full story and a navigation guide.
