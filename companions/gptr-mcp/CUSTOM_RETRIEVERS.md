# Custom social-first retrievers for gptr-mcp (opt-in)

The `gptr-mcp` companion clones **vanilla** upstream GPT Researcher, which ships
a fixed set of retrievers (Tavily, Google, Bing, SearXNG, …). The two retrievers
the rest of this stack's docs reference — **`social_openai`** and
**`x_search`** — are **not** in a vanilla install. They live here, in this
repo, as a first-party add-on you enable once.

This is deliberately **opt-in**: out of the box the companion runs as a stock
GPT Researcher MCP (`RETRIEVER=tavily`). Follow this guide to switch on the
social-first retrievers. Budget ~2 minutes.

> **Why not bundle them into the upstream clone automatically?** The companion's
> whole design is *clone-upstream-at-install, don't vendor* — so you always get
> the latest GPT Researcher without version drift (see
> [README.md](README.md#why-not-bundle-source)). These retrievers are *our*
> code, not upstream's, so they ship here and you graft them onto your clone.

---

## What you get

| Retriever | Backs | How it works |
|---|---|---|
| `social_openai` | Reddit + YouTube (and any domain you list) | OpenAI's `web_search` tool with an `allowed_domains` filter. Reddit threads are resolved to comment text **off-IP** via the [Arctic Shift](https://github.com/ArthurHeitmann/arctic_shift) archive API — reddit.com is never contacted directly (it 403s scrapers and rate-limits by IP). |
| `x_search` | X / Twitter | X search through [Monid](https://monid.ai), a pay-per-call gateway, with **your own key**. Returns posts with text, author and engagement (bookmarks included) as pre-fetched content. Two search sources sit behind the one key; the second is asked when the first fails or finds nothing. |

Reddit results from `social_openai` and every result from `x_search` carry
`raw_content`, so GPT Researcher uses that text and does not scrape the link. When
one of them cannot be read it is dropped, never returned as a bare link. YouTube and any other domain you add to `social_openai` come back as
plain links, which GPT Researcher does open.

> **This covers these two retrievers only.** Tavily and other web retrievers can
> also return X or Reddit links, and GPT Researcher opens those from your IP like
> any other page.

### A note on the Arctic Shift archive (third-party)

`social_openai`'s Reddit path reads the
**[Arctic Shift](https://github.com/ArthurHeitmann/arctic_shift) archive** — a
free, volunteer-run Reddit data archive that is **not affiliated with Reddit or
this project**. A few things to know:

- **Be considerate — it's someone else's free infrastructure.** The resolver
  ships polite defaults: a single-flight lock, a 0.6 s minimum interval between
  calls, per-thread caching, and a hard 100-comment fetch cap. Don't lower
  `ARCTIC_SHIFT_MIN_INTERVAL` or raise `ARCTIC_SHIFT_FETCH_LIMIT` aggressively,
  especially under concurrent research load. If you have heavy or sustained
  Reddit needs, stand up your own backend (see the last bullet) rather than
  leaning on the public instance.
- **It can rate-limit or be down.** On a 429/5xx or timeout the resolver retries
  once, then degrades safely — the Reddit result falls back to the search
  snippet or is dropped (reddit.com is never scraped). An outage lowers quality;
  it never breaks a run.
- **It's an archive — interpret results accordingly.** Comment *text* is
  near-real-time, but **engagement scores lag (~36 h)** on fresh threads. The
  resolver therefore preserves Arctic Shift's returned order instead of
  re-ranking by score, and shows score as metadata only. Agents consuming these
  results should not treat Reddit scores as current.
- **You can turn it off, or swap the backend.** `ARCTIC_SHIFT_ENABLED=false`
  skips the archive entirely (Reddit results then fall back to the OpenAI search
  snippet, or drop). The resolver is backend-pluggable — `RedditCommentResolver`
  runs an ordered list of backends, so a self-hosted or paid off-IP backend can
  be inserted ahead of the snippet fallback without touching the retriever.

---

## Prerequisites

1. **The companion is installed.** You've run `./install.sh` and have a
   `gptr-mcp-source/` directory with a `.venv`. If not, do that first
   ([README.md](README.md#install)).
2. **GPT Researcher at the git tag v3.5.0.** These retrievers rely on the conductor's
   `raw_content > 100` pre-fetch semantics introduced upstream in commit
   `f1e51ebe`, first released in **v3.5.0**. On older versions the
   "never scrape the social URL" behaviour is not validated.
   Both paths below install that tag. PyPI numbers its releases differently, and
   the registry patch does not apply to the PyPI packages (0.14.7 to 0.17.0 tested).
   **This replaces the newer release that `install.sh` pulls in** (0.17.0 in
   December 2026) with code from May 2026.
3. **API keys** for whatever you turn on:
   - `OPENAI_API_KEY` — required by `social_openai` (and by GPT Researcher's LLM).
   - `MONID_API_KEY` — required by `x_search`. Paid, prepaid balance; get one at
     <https://monid.ai> (about $0.0004 per search of up to 20 posts in December
     2026 — check current pricing). Leave it unset and X is not searched; the
     server logs a warning.

---

## Enable it — recommended path (editable library clone)

This clones the GPT Researcher **library** at the pinned tag, grafts the
retrievers on, and installs it editable into the companion's venv. It survives
`gptr-mcp` server updates and keeps the change in a real git repo you can
inspect and re-sync.

```bash
# Run from this directory: companions/gptr-mcp/
COMPANION_DIR="$(pwd)"
GPTR_MCP_SRC="/absolute/path/to/gptr-mcp-source"   # where install.sh cloned the server

# 1. Clone the GPT Researcher library at the pinned tag (sibling of gptr-mcp-source)
git clone https://github.com/assafelovic/gpt-researcher.git ../../../gpt-researcher-source
cd ../../../gpt-researcher-source
git checkout v3.5.0

# 2. Drop in the two first-party retriever packages
cp -r "$COMPANION_DIR/retrievers/social_openai" gpt_researcher/retrievers/
cp -r "$COMPANION_DIR/retrievers/x_search"      gpt_researcher/retrievers/

# 3. Wire them into the registry (3 files)
git apply "$COMPANION_DIR/retrievers/social-retrievers.patch"
git diff --stat        # optional: confirm the 3 files changed

# 4. Install the patched library into the companion venv (overrides the pip-pulled copy).
#    --no-deps because v3.5.0's deps are already satisfied by the gptr-mcp install.
"$GPTR_MCP_SRC/.venv/bin/pip" install -e . --no-deps

# 5. Verify the retrievers resolve (see "Verify" below)
"$GPTR_MCP_SRC/.venv/bin/python" -I - <<'PY'
from gpt_researcher.actions.retriever import get_retriever
assert get_retriever("social_openai"), "social_openai did NOT register"
assert get_retriever("x_search"), "x_search did NOT register"
print("✓ social_openai + x_search registered")
PY
```

---

## Enable it — quick path (patch the installed package)

No second clone to keep, but it edits files inside the venv's `site-packages`,
so **`pip install --upgrade gpt-researcher` wipes it** — you'd re-run this. Use
the editable-clone path above if you expect to update.

```bash
COMPANION_DIR="/absolute/path/to/gigaxity-deep-research/companions/gptr-mcp"
GPTR_MCP_SRC="/absolute/path/to/gptr-mcp-source"

# Replace the PyPI package with the pinned tag, then locate it
"$GPTR_MCP_SRC/.venv/bin/pip" install --force-reinstall --no-deps "gpt-researcher @ git+https://github.com/assafelovic/gpt-researcher@v3.5.0"
PKG="$("$GPTR_MCP_SRC/.venv/bin/python" -I -c 'import gpt_researcher,os;print(os.path.dirname(gpt_researcher.__file__))')"

# Copy the packages in
cp -r "$COMPANION_DIR/retrievers/social_openai" "$PKG/retrievers/"
cp -r "$COMPANION_DIR/retrievers/x_search"      "$PKG/retrievers/"

# Apply the patch from the site-packages root (-p1 strips the leading a/)
( cd "$(dirname "$PKG")" && patch -p1 < "$COMPANION_DIR/retrievers/social-retrievers.patch" )

# Verify
"$GPTR_MCP_SRC/.venv/bin/python" -I -c "from gpt_researcher.actions.retriever import get_retriever; assert get_retriever('social_openai') and get_retriever('x_search'); print('✓ registered')"
```

---

## The registry change (for reference / manual application)

The patch touches three files. If you'd rather not use the patch file, apply
these by hand to the GPT Researcher library:

**`gpt_researcher/retrievers/__init__.py`** — add the imports and `__all__` entries:

```python
from .social_openai.social_openai import SocialOpenAIRetriever
from .x_search.x_search import XSearch
# ... and add "SocialOpenAIRetriever", "XSearch" to the __all__ list
```

**`gpt_researcher/retrievers/utils.py`** — add to `VALID_RETRIEVERS`:

```python
    "social_openai",
    "x_search",
```

**`gpt_researcher/actions/retriever.py`** — add two `case` branches to `get_retriever()`:

```python
        case "social_openai":
            from gpt_researcher.retrievers import SocialOpenAIRetriever
            return SocialOpenAIRetriever

        case "x_search":
            from gpt_researcher.retrievers import XSearch
            return XSearch
```

The full unified diff is in [`retrievers/social-retrievers.patch`](retrievers/social-retrievers.patch).

---

## Configure

Once the retrievers are registered, point `RETRIEVER` at them. Recommended
full social-first config (Reddit + YouTube via `social_openai`, X via native
`x_search`):

```json
"gptr-mcp": {
  "type": "stdio",
  "command": "/absolute/path/to/gptr-mcp-source/.venv/bin/python",
  "args": ["/absolute/path/to/gptr-mcp-source/server.py"],
  "cwd": "/absolute/path/to/gptr-mcp-source",
  "env": {
    "OPENAI_API_KEY": "your-openai-api-key-placeholder",
    "TAVILY_API_KEY": "your-tavily-api-key-placeholder",
    "MONID_API_KEY": "your-monid-api-key-placeholder",
    "RETRIEVER": "social_openai,x_search,tavily",
    "SOCIAL_OPENAI_DOMAINS": "reddit.com,youtube.com",
    "SOCIAL_OPENAI_MODEL": "gpt-4o",
    "FAST_LLM": "openai:gpt-4o-mini",
    "SMART_LLM": "openai:gpt-4o",
    "STRATEGIC_LLM": "openai:gpt-4o-mini"
  }
}
```

Note `x.com` is **dropped** from `SOCIAL_OPENAI_DOMAINS` here — X is handled by
the native `x_search` retriever, which returns the posts themselves.

**No Monid key?** Drop `x_search`. X is then not covered:

```jsonc
"RETRIEVER": "social_openai,tavily",
"SOCIAL_OPENAI_DOMAINS": "reddit.com,youtube.com",
```

Don't add `x.com` to `SOCIAL_OPENAI_DOMAINS` as a substitute. That returns bare
links with no post text, which GPT Researcher then opens from your IP.

### Environment variables

**`social_openai`**

| Var | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | *(required)* | OpenAI key. |
| `SOCIAL_OPENAI_DOMAINS` | `reddit.com` | Comma-separated domains the web-search is filtered to. |
| `SOCIAL_OPENAI_MODEL` | `gpt-4o` | Must be `gpt-4o` or higher — `gpt-4o-mini` does **not** support the `filters` parameter in `web_search`. |

**Arctic Shift (Reddit off-IP resolver, used by `social_openai`)**

| Var | Default | Purpose |
|---|---|---|
| `ARCTIC_SHIFT_ENABLED` | `true` | Set `false` to skip the archive call (Reddit results then fall back to the search snippet, or drop). |
| `ARCTIC_SHIFT_BASE_URL` | `https://arctic-shift.photon-reddit.com/api` | Host-allowlisted to `*.photon-reddit.com`. |
| `ARCTIC_SHIFT_FETCH_LIMIT` | `100` | Comments fetched per thread (API caps at 100). |
| `ARCTIC_SHIFT_MAX_COMMENTS` | `30` | Comments rendered into `raw_content`. |
| `ARCTIC_SHIFT_MAX_CHARS` | `6000` | Cap on a thread's rendered text. |
| `ARCTIC_SHIFT_TIMEOUT` | `15` | Seconds. |
| `ARCTIC_SHIFT_MIN_INTERVAL` | `0.6` | Min seconds between archive calls (polite to the volunteer API). |

**`x_search`**

| Var | Default | Purpose |
|---|---|---|
| `MONID_API_KEY` | *(required)* | Your Monid key. Unset: X is not searched, and the server logs a warning. |
| `X_SEARCH_QUERY_TYPE` | `Top` | `Top` (popular) or `Latest`. |
| `X_SEARCH_MAX_CALLS_PER_WINDOW` | `60` | Process-wide cap on paid calls per rolling window. `0` allows none. |
| `X_SEARCH_WINDOW_SECONDS` | `300` | Length of that window. |
| `X_SEARCH_TIMEOUT` | `45` | Seconds to wait for one source before moving on. A single slow reply can overrun it. |
| `X_SEARCH_FILTER_RETWEETS` | `true` | Appends `-filter:retweets` to the query. |
| `X_SEARCH_QUERY_LANG` | *(empty)* | Optional `lang:` filter. |
| `X_SEARCH_MAX_CHARS` | `4000` | Cap on a post's text, and on a quoted post's (at least 100). Author and engagement lines come on top. |

A sub-query makes one paid call, or two when the first source fails or finds nothing. Each call carries
a `maxCost` of $0.002. `x_search` is read-only: it can reach two fixed paths on `api.monid.ai` and two
fixed search endpoints behind them, and it refuses redirects. Results are reused for ten minutes.

**Both sources depend on Monid**, and in testing they often returned the same posts, so they may share an
upstream. The second one covers a failed request, not an outage of the gateway.

**X search is a sample.** No source returns every post, and a post can match without containing every
word of the query. Don't read "no posts found" as "nobody posted".

---

## Verify it's working

**1. The retrievers register** (the load-bearing check — see the footgun below). `-I` makes Python
ignore the current folder, so a library clone there cannot pass for the installed package:

```bash
/absolute/path/to/gptr-mcp-source/.venv/bin/python -I -c \
  "from gpt_researcher.actions.retriever import get_retriever; \
   assert get_retriever('social_openai') and get_retriever('x_search'); \
   print('✓ registered')"
```

**2. X search works with your key** — this prints posts, or the reason there are none:

```bash
MONID_API_KEY=your-key /absolute/path/to/gptr-mcp-source/.venv/bin/python \
  -m gpt_researcher.retrievers.x_search.x_search "your query"
```

**3. Live smoke** — restart Claude Code (or your harness), then call
`mcp__gptr-mcp__quick_search` with a social query (e.g. *"what do people on
Reddit think about <topic>"*). You should get Reddit comment text, not bare
links. `quick_search` only asks the first retriever in `RETRIEVER`, so check X with
`deep_research` or with step 2.

**4. (optional) Unit tests** — each package ships its own tests
(`test_reddit_resolver.py`, `test_x_search.py`). They need no network and no keys:

```bash
/absolute/path/to/gptr-mcp-source/.venv/bin/python -m unittest \
  gpt_researcher.retrievers.social_openai.test_reddit_resolver \
  gpt_researcher.retrievers.x_search.test_x_search
```

### ⚠️ The silent-fallback footgun

GPT Researcher checks every name in `RETRIEVER` against the folders in
`gpt_researcher/retrievers/`. **One unknown name replaces the whole list with
Tavily alone.** The only sign is a warning line in the server output; the tool
call succeeds and the social results are just missing. If the folder is there but
the patch is not applied, the name passes that check and Tavily answers in its
place, with no warning at all. **Always run check #1 above** after enabling, and
remove `twitterapi` from `RETRIEVER` if you used the old add-on.

---

## Upgrading from `twitterapi`

TwitterAPI.io, which the old `twitterapi` retriever called, closed on 2026-12-19. Its API answers HTTP
410, and the old retriever turned that into an empty result, so `deep_research` skipped X without an
error. To move to `x_search`:

1. **Undo the old add-on.**
   - *Editable clone:* in your GPT Researcher clone, run `git checkout -- gpt_researcher` (this drops every
     edit you made there, so save your own first), then delete `gpt_researcher/retrievers/twitterapi/`.
   - *Patched package:* delete `retrievers/twitterapi/` from the installed package. The quick path's own
     reinstall step undoes the rest.
2. **Install the new one.** For an editable clone, set `COMPANION_DIR` and `GPTR_MCP_SRC` to absolute paths,
   `cd` into the clone, and repeat steps 2 to 5 of
   [the recommended path](#enable-it--recommended-path-editable-library-clone). Otherwise repeat all of
   [the quick path](#enable-it--quick-path-patch-the-installed-package).
3. **Change your config:** `twitterapi` becomes `x_search` in `RETRIEVER`, and `TWITTERAPI_IO_KEY` becomes
   `MONID_API_KEY`. Leaving the old name in `RETRIEVER` switches off **every** retriever except Tavily.

The `TWITTERAPI_*` variables are no longer read. Reply enrichment (`TWITTERAPI_REPLY_TOP_K`) and
multi-page searches have no replacement.

---

## Updating / re-syncing

- **Editable-clone path:** to move to a newer GPT Researcher, `cd` into
  `gpt-researcher-source`, `git fetch`, check out the new tag, re-apply the
  patch if it doesn't carry forward (`git apply` will tell you), and re-run
  `pip install -e . --no-deps`. Re-run verify check #1.
- **Patched-package path:** any `pip install --upgrade gpt-researcher` removes
  the retrievers — re-run the quick-path steps after upgrading. (This is the
  reason the editable-clone path is recommended.)
- **If the patch fails to apply** on a newer version, the three registry files
  were refactored upstream — apply the change by hand from
  [the reference section above](#the-registry-change-for-reference--manual-application).

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Social queries return generic web results, no Reddit/X | Retrievers didn't register → silent Tavily fallback | Run verify check #1; re-apply the patch in the **correct venv**. |
| `social_openai` errors on `filters` | `SOCIAL_OPENAI_MODEL=gpt-4o-mini` | Use `gpt-4o` or higher — mini doesn't support `web_search` domain filters. |
| No X results despite `x_search` in `RETRIEVER` | `MONID_API_KEY` unset or refused, no credit left, spend cap reached, or both sources down | `deep_research` returns no error; the reason is in the server log (`x_search:` lines). Verify check #2 tests the key and the sources, but it runs in its own process, so it cannot see the server's spend cap. |
| Reddit results thin or missing | Arctic Shift unreachable / thread not archived | `social_openai` never scrapes Reddit; thin threads fall back to the search snippet or drop. Check `ARCTIC_SHIFT_ENABLED`. |
| Patch `git apply` fails | gpt-researcher not at v3.5.0, or upstream refactored the files | Check out `v3.5.0`, or apply the change manually. |

---

## License

These retrievers are MIT (same as this repo and upstream `gptr-mcp` /
`gpt-researcher`) — compatible to redistribute and modify.
