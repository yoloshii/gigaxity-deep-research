# GPT Researcher MCP companion

The seventh MCP in the deep research stack. Specializes in **social-first research** — queries that benefit from real-world opinions, community knowledge, or platform-specific discussions (Reddit, X/Twitter, YouTube).

This companion **does not vendor source code** — `gptr-mcp` is an actively maintained standalone project at https://github.com/assafelovic/gptr-mcp (MIT). We bundle only an install script, an environment template tuned for social-first research, and the config block that wires it into the rest of the stack.

## Why social-first research?

Web search and documentation lookup miss two patterns that AI agents need:

1. **Lived-experience knowledge** — "What does it actually feel like to switch from X to Y?" "What unexpected gotchas hit people who deployed this?" Answers live on Reddit, X, and YouTube comments, not in docs.
2. **Recency tied to community sentiment** — "Are people happy with the new release?" "What's the consensus on this design choice?" Search engines surface news; the actual sentiment lives on social platforms.

The `social_openai` and `x_search` retrievers surface this kind of content — Reddit comments (read off-IP through Monid, with your own key), YouTube, and native X/Twitter search. They're a **first-party opt-in add-on shipped in this companion** (not part of a vanilla GPT Researcher install); enable them once via **[CUSTOM_RETRIEVERS.md](CUSTOM_RETRIEVERS.md)**. Paired with the rest of the stack you cover docs (Context7) + code (Exa) + general web (Jina) + real-people-experiences (gptr-mcp).

## Install

The `install.sh` script clones gptr-mcp upstream into a sibling directory and builds a venv. It does not modify the parent repo.

```bash
cd companions/gptr-mcp
./install.sh
```

What it does:

```bash
# Clones upstream into a sibling of the parent repo (NOT into companions/).
# If your parent repo lives at $HOME/Projects/gigaxity-deep-research,
# the source lands at $HOME/Projects/gptr-mcp-source.
git clone https://github.com/assafelovic/gptr-mcp.git ../../../gptr-mcp-source

# Optional: pin a ref instead of tracking master
cd ../../../gptr-mcp-source
git checkout <tag-or-commit>      # e.g. v0.x.y; defaults to master

# Creates a venv next to the source
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```

`./install.sh` accepts `GPTR_MCP_REF=<tag-or-commit>` for the same effect — the default is `master`. You can run those steps yourself if you'd rather not run a script.

## Configure

```bash
cd ../../../gptr-mcp-source
cp ../gigaxity-deep-research/companions/gptr-mcp/env.example .env
```

Edit `.env` to set:

- `OPENAI_API_KEY` — required for the underlying LLM (and the `social_openai` retriever, once enabled)
- `TAVILY_API_KEY` — required for the default web retriever (https://tavily.com)

Out of the box `.env` runs the stock `tavily` retriever. To turn on the social-first retrievers, see **[Enable social-first retrievers](#enable-social-first-retrievers-opt-in)** below.

## Register with Claude Code

Add to `~/.claude.json` under `mcpServers`:

```json
"gptr-mcp": {
  "type": "stdio",
  "command": "/absolute/path/to/gptr-mcp-source/.venv/bin/python",
  "args": ["/absolute/path/to/gptr-mcp-source/server.py"],
  "cwd": "/absolute/path/to/gptr-mcp-source",
  "env": {
    "OPENAI_API_KEY": "your-openai-api-key-placeholder",
    "TAVILY_API_KEY": "your-tavily-api-key-placeholder",
    "RETRIEVER": "tavily",
    "FAST_LLM": "openai:gpt-6-luna",
    "SMART_LLM": "openai:gpt-6.1-terra",
    "STRATEGIC_LLM": "openai:gpt-6-luna"
  }
}
```

This is the stock vanilla config. For the social-first retrievers, switch `RETRIEVER` per [Enable social-first retrievers](#enable-social-first-retrievers-opt-in) below.

After restart, five tools become callable:

- `mcp__gptr-mcp__quick_search` — fast social-first lookup
- `mcp__gptr-mcp__deep_research` — multi-hop social-first research
- `mcp__gptr-mcp__get_research_context` — retrieve prior research session context
- `mcp__gptr-mcp__get_research_sources` — extract sources from prior research
- `mcp__gptr-mcp__write_report` — write a report from a prior `deep_research` session

## Enable social-first retrievers (opt-in)

`social_openai` (Reddit + YouTube) and `x_search` (native X/Twitter) are first-party retrievers shipped in this companion under [`retrievers/`](retrievers/) — they are **not** in a vanilla GPT Researcher install. Turning them on is a one-time ~2-minute step: clone the GPT Researcher library at the pinned tag (`v3.9.1`), drop the two packages in, apply a 3-file registry patch, install it editable into the venv.

**Full procedure: [CUSTOM_RETRIEVERS.md](CUSTOM_RETRIEVERS.md).**

Once enabled, switch the `gptr-mcp` `env` block to the social-first config:

```json
  "env": {
    "OPENAI_API_KEY": "your-openai-api-key-placeholder",
    "TAVILY_API_KEY": "your-tavily-api-key-placeholder",
    "MONID_API_KEY": "your-monid-api-key-placeholder",
    "RETRIEVER": "social_openai,x_search,tavily",
    "SOCIAL_OPENAI_DOMAINS": "reddit.com,youtube.com",
    "SOCIAL_OPENAI_MODEL": "gpt-6-luna",
    "FAST_LLM": "openai:gpt-6-luna",
    "SMART_LLM": "openai:gpt-6.1-terra",
    "STRATEGIC_LLM": "openai:gpt-6-luna"
  }
```

- X is handled by the native `x_search` retriever, so `x.com` is dropped from `SOCIAL_OPENAI_DOMAINS`. No Monid key? Drop `x_search`; X is then not covered, and Reddit comments are not read. Adding `x.com` to `SOCIAL_OPENAI_DOMAINS` does not help: those links come without post text and are dropped.
- Upgrading from the old `twitterapi` retriever? TwitterAPI.io closed on 2026-12-19. See [Upgrading](CUSTOM_RETRIEVERS.md#upgrading-from-twitterapi).
- ⚠️ Pointing `RETRIEVER` at `social_openai`/`x_search` **without** enabling them makes GPT Researcher silently fall back to Tavily — no error, no social results. Run the verify step in CUSTOM_RETRIEVERS.md after enabling.

## When to route here

The bundled [`research-workflow` skill](../../skills/research-workflow/SKILL.md) routes to gptr-mcp on these signals:

| Signal | Route |
|---|---|
| Query mentions Reddit or YouTube explicitly | `mcp__gptr-mcp__quick_search` |
| Query needs X/Twitter posts | `mcp__gptr-mcp__deep_research` (`quick_search` asks only the first retriever, which is not `x_search`) |
| Query asks for "real user experiences" / "what people think" / "honest opinions" | `mcp__gptr-mcp__quick_search` |
| Query asks about troubleshooting where official docs are insufficient | `mcp__gptr-mcp__quick_search` (with site filter `site:reddit.com`) |
| Query needs cross-platform community sentiment | `mcp__gptr-mcp__deep_research` |
| Query is generic factual/documentation/comparison | NOT gptr-mcp — use Context7 / Exa / Jina / gigaxity instead |

LinkedIn-specific queries don't route here (gptr-mcp's social retriever doesn't include LinkedIn). For LinkedIn, use `mcp__exa__web_search_advanced_exa` with `includeDomains=["linkedin.com"]` — a real multi-domain filter. Jina's `site` argument also works (it returned HTTP 500 during a ~2026-08-01 upstream incident, verified recovered 2026-08-03) but takes a single domain only.

## Cost notes

Every `social_openai` search is one OpenAI call with web search: about $0.02 on `gpt-6-luna` in December 2026, most of it OpenAI's fee per search. A `deep_research` run followed by `write_report` came to $0.04–$0.06 in two tests, by GPT Researcher's own count, which leaves out the `social_openai` searches. Tavily and Monid are billed separately. For cheaper reports, set `SMART_LLM` to `openai:gpt-6-luna`. Any other model for `SOCIAL_OPENAI_MODEL` has to support domain filters in OpenAI's `web_search` tool.

OpenAI shuts down `gpt-4o`, `gpt-4o-mini`, `gpt-4.1` and `gpt-4.1-mini` on 2027-01-14. A config from before v0.17.0 stops working then: see [Upgrading from v0.16.0](CUSTOM_RETRIEVERS.md#upgrading-from-v0160).

## License

MIT. Upstream `gptr-mcp` is also MIT — compatible with this repo's licensing.

## Why not bundle source?

`gptr-mcp` and `gpt-researcher` are substantial active projects (~5K LOC combined, weekly commits). Vendoring would commit us to upstream syncing on every release. Cloning at install time gets the user the latest version without baking in version drift.

The `install.sh` here is the integration glue, not the project itself. Same pattern as SearXNG.

The one thing this companion *does* ship is our own first-party retriever add-on under [`retrievers/`](retrievers/) (`social_openai` + `x_search`) — that's our code, not upstream's, so it carries no upstream-sync burden. It's grafted onto your clone as an opt-in step; see [CUSTOM_RETRIEVERS.md](CUSTOM_RETRIEVERS.md).
