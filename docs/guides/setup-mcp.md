# Setting up Gigaxity Deep Research as an MCP server for Claude Code

This guide walks through registering the server with Claude Code as an MCP stdio server, the recommended setup for individual developers.

## What you'll get

After this setup, seven tools become available to Claude Code — three primitives plus four deep-research tools:

- `mcp__gigaxity-deep-research__search` — raw multi-source aggregation, no LLM call
- `mcp__gigaxity-deep-research__vertical_search` — one SearXNG category (videos, science, it, docs, packages), no LLM call
- `mcp__gigaxity-deep-research__research` — combined search + synthesis in a single call
- `mcp__gigaxity-deep-research__ask` — fast conversational answer (direct LLM, no search hop)
- `mcp__gigaxity-deep-research__discover` — exploratory expansion + gap detection
- `mcp__gigaxity-deep-research__synthesize` — citation-aware multi-source synthesis over pre-gathered content
- `mcp__gigaxity-deep-research__reason` — chain-of-thought reasoning over the LLM's own knowledge with depth control

## Prerequisites

- Python 3.11+
- An OpenRouter API key — https://openrouter.ai/keys
- A SearXNG instance — see [Setting up SearXNG](#setting-up-searxng) below if you don't have one
- Claude Code installed

## Install the server

```bash
git clone https://github.com/yoloshii/gigaxity-deep-research.git
cd gigaxity-deep-research

python -m venv .venv
source .venv/bin/activate
pip install -e .
```

Use a virtualenv (not system Python) — Claude Code launches the MCP subprocess and needs a stable, isolated runtime.

## Configure environment

```bash
cp .env.example .env
```

Edit `.env`:

```bash
RESEARCH_LLM_API_KEY=sk-or-v1-your-key-placeholder
RESEARCH_SEARXNG_HOST=http://localhost:8888
```

That's the minimum. The rest of the variables have working defaults.

## Smoke test

```bash
python run_mcp.py < /dev/null
```

The process should start, log "FastMCP server running over stdio," and wait. `Ctrl+C` to exit. If it crashes, see [Troubleshooting](../troubleshooting.md).

## Register with Claude Code

Open `~/.claude.json` (or wherever your global Claude Code config lives). Find the `mcpServers` object and add:

```json
"gigaxity-deep-research": {
  "type": "stdio",
  "command": "/absolute/path/to/gigaxity-deep-research/.venv/bin/python",
  "args": ["/absolute/path/to/gigaxity-deep-research/run_mcp.py"],
  "env": {
    "RESEARCH_LLM_API_BASE": "https://openrouter.ai/api/v1",
    "RESEARCH_LLM_API_KEY": "YOUR_OPENROUTER_API_KEY",
    "RESEARCH_LLM_MODEL": "qwen/qwen3-30b-a3b-thinking-2507",
    "RESEARCH_SEARXNG_HOST": "http://localhost:8888"
  }
}
```

Use **absolute paths**. Replace `YOUR_OPENROUTER_API_KEY` with your real key, or omit `env` entirely and rely on the `.env` file the venv reads at startup.

## Restart Claude Code

After restart, the seven tools should appear under the alias `gigaxity-deep-research`. Confirm by typing `/mcp` in Claude Code — you should see the alias listed with a green dot.

## Install the bundled skill (recommended)

The skill teaches the agent when to call which tool across the full Triple Stack. Without it, the agent has to figure out the routing itself.

```bash
mkdir -p ~/.claude/skills
ln -s "$(pwd)/skills/research-workflow" ~/.claude/skills/research-workflow
```

Symlinking lets you edit the skill in the repo and have changes picked up without redeploying.

## Try it

Ask Claude Code something outside its training cutoff or something requiring fresh sources:

- "What's the current latency profile of OpenRouter's `qwen/qwen3-30b-a3b-thinking-2507` model?"
- "Compare the 2026 versions of FastAPI and Litestar."
- "What's the latest CVE on `httpx`?"

If the agent calls one of the seven tools and returns a citation-backed answer, the install is working.

## Setting up SearXNG

If you don't have a SearXNG instance, the simplest path is Docker:

```bash
docker run -d \
  --name searxng \
  -p 127.0.0.1:8888:8080 \
  -v ./searxng:/etc/searxng \
  -e BASE_URL=http://localhost:8888 \
  searxng/searxng:latest
```

Then in `.env`:

```bash
RESEARCH_SEARXNG_HOST=http://localhost:8888
```

Verify: `curl http://localhost:8888/healthz` should return `OK`.

For a public instance, pick one from https://searx.space/ that explicitly advertises JSON API support and set `RESEARCH_SEARXNG_HOST` to its URL.

## Multi-tenant deployments

If multiple developers share one server, each request can include an `X-OpenRouter-Api-Key` header that overrides the env-configured key. The MCP surface accepts this via the optional `openrouter_api_key` parameter on every tool call. The REST surface accepts it as a header.

This means the server holds an "owner" key (used for the request that didn't specify one) and each user's per-request key gets billed to their own OpenRouter account.

## What's next

- [Triple Stack setup](triple-stack-setup.md) — wire up the other five companion MCPs for the full deep research workflow
- [Configuration reference](../reference/configuration.md) — every env var explained
- [MCP tool reference](../reference/mcp-tools.md) — full input/output reference for all seven tools
