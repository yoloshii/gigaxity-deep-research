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
| `social_openai` | Reddit + YouTube (and any domain you list) | OpenAI's `web_search` tool with an `allowed_domains` filter. Reddit threads are read through [Monid](https://monid.ai) with **your own key**: title, comments and scores. reddit.com is never contacted directly (it 403s scrapers and rate-limits by IP). |
| `x_search` | X / Twitter | X search through [Monid](https://monid.ai), a pay-per-call gateway, with **your own key**. Returns posts with text, author and engagement (bookmarks included) as pre-fetched content. Three search sources sit behind the one key; the next is asked when one fails or finds nothing. |

Reddit results from `social_openai` and every result from `x_search` carry
`raw_content`, so GPT Researcher uses that text and does not scrape the link. When
one of them cannot be read it is dropped, never returned as a bare link. X links found by `social_openai` are dropped
too. YouTube and any other domain you add to `social_openai` come back as
plain links, which GPT Researcher does open.

> **This covers these two retrievers only.** Tavily and other web retrievers can
> also return X or Reddit links, and GPT Researcher opens those from your IP like
> any other page.

### Where Reddit threads come from

Up to v0.15.0 the text came from the free Arctic Shift archive. Reddit cut the archive off in December 2026,
so threads are now read live through Monid with **your own key**, the same key `x_search` uses.

- **One paid call per thread**, about $0.0005 in December 2026, or two when the first source fails or finds
  nothing. A research run with ten Reddit threads costs about half a cent. Each call carries a `maxCost` of
  $0.001, and `REDDIT_MAX_CALLS_PER_WINDOW` caps the calls.
- **You get the title and up to about 25 comments**, in Reddit's own order, up to `REDDIT_MAX_CHARS`. The post's own
  text is not included. The header gives Reddit's total ("12 of 144 in the thread"), so a sample is not taken for
  the whole thread. When the backup source answers, there is no title and no total: the header then says how many
  comments were read ("12 of 60 read").
- **No key, no credit, or both sources down:** the thread falls back to what the search returned for it, marked as
  a search snippet, or is dropped. OpenAI's search often returns a bare link, so without a key expect most threads to
  be dropped. The server log says why (`reddit` lines). reddit.com is never opened.
- **A thread is reused for ten minutes,** and a failed one is not tried again for one. A read that timed out may still be charged.
- **Turn it off** with `REDDIT_COMMENTS_ENABLED=false`. An old `ARCTIC_SHIFT_ENABLED=false` still counts.
- **Use your own backend:** `RedditCommentResolver` takes an ordered list of backends, so a self-hosted one can
  replace Monid without touching the retriever.

---

## Prerequisites

1. **The companion is installed.** You've run `./install.sh` and have a
   `gptr-mcp-source/` directory with a `.venv`. If not, do that first
   ([README.md](README.md#install)).
2. **GPT Researcher at the git tag v3.9.1**, and Python 3.12 or newer. The registry
   patch is made for that tag, and both paths below install it. **This replaces the
   release that `install.sh` pulls in from PyPI** (0.17.0 in December 2026, which is older;
   v3.9.1 calls itself 0.18.1).
3. **API keys** for whatever you turn on:
   - `OPENAI_API_KEY` — required by `social_openai` (and by GPT Researcher's LLM).
   - `MONID_API_KEY` — required by `x_search`, and by `social_openai` for Reddit
     comments. Paid, prepaid balance; get one at <https://monid.ai>. In December
     2026 a search of up to 20 posts cost about $0.0004, or $0.003 when the first
     two sources fail, and a Reddit thread about $0.0005 (check current pricing).
     Leave it unset and X is not searched and Reddit comments are not read;
     the server logs an error.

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
git checkout v3.9.1

# 2. Drop in the two first-party retriever packages
cp -r "$COMPANION_DIR/retrievers/social_openai" gpt_researcher/retrievers/
cp -r "$COMPANION_DIR/retrievers/x_search"      gpt_researcher/retrievers/

# 3. Wire them into the registry (3 files)
git apply "$COMPANION_DIR/retrievers/social-retrievers.patch"
git diff --stat        # optional: confirm the 3 files changed

# 4. Install the patched library into the companion venv (overrides the pip-pulled copy)
"$GPTR_MCP_SRC/.venv/bin/pip" install -e .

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
"$GPTR_MCP_SRC/.venv/bin/pip" install --force-reinstall --no-deps "gpt-researcher @ git+https://github.com/assafelovic/gpt-researcher@v3.9.1"
"$GPTR_MCP_SRC/.venv/bin/pip" install langchain-mcp-adapters      # new in v3.9.1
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
    "SOCIAL_OPENAI_MODEL": "gpt-6-luna",
    "FAST_LLM": "openai:gpt-6-luna",
    "SMART_LLM": "openai:gpt-6.1-terra",
    "STRATEGIC_LLM": "openai:gpt-6-luna"
  }
}
```

Note `x.com` is **dropped** from `SOCIAL_OPENAI_DOMAINS` here — X is handled by
the native `x_search` retriever, which returns the posts themselves.

**No Monid key?** Drop `x_search`. X is then not covered, and Reddit threads come back as short search snippets or not at all:

```jsonc
"RETRIEVER": "social_openai,tavily",
"SOCIAL_OPENAI_DOMAINS": "reddit.com,youtube.com",
```

Adding `x.com` to `SOCIAL_OPENAI_DOMAINS` is no substitute: the search returns bare
links with no post text, so `social_openai` drops them.

### Environment variables

**`social_openai`**

| Var | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | *(required)* | OpenAI key. |
| `SOCIAL_OPENAI_DOMAINS` | `reddit.com` | Comma-separated domains the web-search is filtered to. |
| `SOCIAL_OPENAI_MODEL` | `gpt-6-luna` | Must support the `filters` parameter of OpenAI's `web_search` tool. |

**Reddit threads (used by `social_openai`)**

| Var | Default | Purpose |
|---|---|---|
| `MONID_API_KEY` | *(needed for comments)* | Your Monid key, shared with `x_search`. Unset: Reddit comments are not read, and the server logs an error. |
| `REDDIT_COMMENTS_ENABLED` | `true` | `false` makes no paid Reddit call. When it is not set, an old `ARCTIC_SHIFT_ENABLED` still counts, with its old rule: anything but `true`, `1`, `yes` or `on` means off. |
| `REDDIT_MAX_COMMENTS` | `30` | Comments rendered into `raw_content`. |
| `REDDIT_MAX_CHARS` | `6000` | Cap on a thread's rendered text, or on the search snippet used instead (at least 500). |
| `REDDIT_TIMEOUT` | `45` | Seconds to wait for one source before moving on. |
| `REDDIT_MAX_CALLS_PER_WINDOW` | `60` | Process-wide cap on paid calls per rolling window, separate from the one for X. `0` allows none. |
| `REDDIT_WINDOW_SECONDS` | `300` | Length of that window. |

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

A sub-query makes one paid call, or up to three when sources fail or find nothing. The first two sources carry
a `maxCost` of $0.002. The third costs about seven times as much, is the most reliable, and carries $0.0035; it is
asked only when the first two leave the search unanswered. `x_search` is read-only: it can reach two fixed paths on `api.monid.ai` and two
fixed search endpoints behind them, and it refuses redirects. Results are reused for ten minutes, a failed search
for one.

**All three sources depend on Monid.** The first two often returned the same posts in testing and failed together
on 2026-12-30, so they may share an upstream; that is what the third is for. None of them covers an outage of the
gateway.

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

   And one Reddit thread (any public thread link will do). This makes a paid call:

```bash
MONID_API_KEY=your-key /absolute/path/to/gptr-mcp-source/.venv/bin/python \
  -m gpt_researcher.retrievers.social_openai.reddit_resolver "https://www.reddit.com/r/Python/comments/1txuzkb/"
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

## Upgrading from v0.16.0

OpenAI shuts down `gpt-4o` and `gpt-4o-mini` on **2027-01-14**. Up to v0.16.0 every config in this repo used them, and
`social_openai` fell back to `gpt-4o` when no model was set. Change the models **and** move to GPT Researcher v3.9.1:
the newer version knows which settings the newer models accept.

1. **Models**, in the `env` block of your MCP config or in `.env`: `SOCIAL_OPENAI_MODEL=gpt-6-luna`,
   `FAST_LLM=openai:gpt-6-luna`, `STRATEGIC_LLM=openai:gpt-6-luna`, `SMART_LLM=openai:gpt-6.1-terra`.
2. **Library.**
   - *Editable clone:* in your GPT Researcher clone, run `git checkout -- gpt_researcher` (this drops every edit you
     made there, so save your own first), delete `gpt_researcher/retrievers/social_openai/` and
     `gpt_researcher/retrievers/x_search/`, and run `git fetch --tags`. Set `COMPANION_DIR` and `GPTR_MCP_SRC` to
     absolute paths and repeat [the recommended path](#enable-it--recommended-path-editable-library-clone) from
     `git checkout v3.9.1` on.
   - *Patched package:* repeat all of [the quick path](#enable-it--quick-path-patch-the-installed-package).
3. **Restart the server.**

GPT Researcher now picks relevant passages by keyword unless told otherwise. `CONTEXT_FILTER=embeddings` keeps the old
way, which makes small embedding calls to OpenAI. It also refuses to open private or local addresses;
`ALLOW_PRIVATE_URLS=true` allows them.

---

## Upgrading from v0.15.0

The retrievers are copied into your GPT Researcher install, so updating this repo does not update them. Copy both
packages again and restart the server. Copy **both**: `social_openai` now uses a file in `x_search`. Installing the
new library as in [Upgrading from v0.16.0](#upgrading-from-v0160) does that too, so do that instead of the block
below, which only updates the two packages:

```bash
COMPANION_DIR="/absolute/path/to/gigaxity-deep-research/companions/gptr-mcp"
GPTR_MCP_SRC="/absolute/path/to/gptr-mcp-source"

# The installed library: your editable clone, or the package inside the venv
PKG="$("$GPTR_MCP_SRC/.venv/bin/python" -I -c 'import gpt_researcher,os;print(os.path.dirname(gpt_researcher.__file__))')"

cp -r "$COMPANION_DIR/retrievers/social_openai" "$PKG/retrievers/"
cp -r "$COMPANION_DIR/retrievers/x_search"      "$PKG/retrievers/"

# Verify
"$GPTR_MCP_SRC/.venv/bin/python" -I -c "from gpt_researcher.actions.retriever import get_retriever; from gpt_researcher.retrievers.social_openai.reddit_resolver import MonidBackend; assert get_retriever('social_openai') and get_retriever('x_search'); print('✓ updated')"
```

`ARCTIC_SHIFT_MAX_COMMENTS` and `ARCTIC_SHIFT_MAX_CHARS` are now `REDDIT_MAX_COMMENTS` and `REDDIT_MAX_CHARS`. The other
`ARCTIC_SHIFT_*` variables are gone, except that `ARCTIC_SHIFT_ENABLED=false` still switches the reader off.

`social_openai` no longer returns X links, even when `x.com` is among its domains: they came without post text, and
GPT Researcher then opened them from your IP. `x_search` reads X.

**If `MONID_API_KEY` is already set, Reddit threads now spend from that balance too.** To avoid that, set
`REDDIT_COMMENTS_ENABLED=false`.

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
  `pip install -e .`. Re-run verify check #1.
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
| `SocialOpenAIRetriever error` in the server log, no Reddit or YouTube results | `SOCIAL_OPENAI_MODEL` names a model that OpenAI has shut down (`gpt-4o` from 2027-01-14), or one without `web_search` domain filters | Use `gpt-6-luna`. |
| No X results despite `x_search` in `RETRIEVER` | `MONID_API_KEY` unset or refused, no credit left, spend cap reached, or every source down | `deep_research` returns no error; the reason is in the server log (`x_search:` lines). Verify check #2 tests the key and the sources, but it runs in its own process, so it cannot see the server's spend cap. |
| Reddit results thin, missing or marked "search snippet" | `MONID_API_KEY` unset or refused, no credit left, spend cap reached, or both sources down | The reason is in the server log (`reddit` lines). Test the key and one thread with `python -m gpt_researcher.retrievers.social_openai.reddit_resolver <thread URL>`. |
| Patch `git apply` fails | gpt-researcher not at v3.9.1, or upstream refactored the files | Check out `v3.9.1`, or apply the change manually. |

---

## License

These retrievers are MIT (same as this repo and upstream `gptr-mcp` /
`gpt-researcher`) — compatible to redistribute and modify.
