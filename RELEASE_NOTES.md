# Release notes

## v0.17.2 (2026-12-31)

**The SearXNG companion's port was open to every network, and its general searches had gone thin.** Config and docs only.

- **The port now listens on `127.0.0.1`.** Docker's published ports bypass ufw, so on a server anyone could use the instance, which has no login. **If the main project runs in Docker on Linux,** start the companion with `SEARXNG_BIND=172.17.0.1`, or it loses its search source: [details](companions/searxng/README.md#wire-to-the-parent-project).
- **Three more general engines:** Google CSE, Yahoo and Purili. In ten searches each from a home and a datacenter address, all three answered every time, and a search returned 36 to 56 results. Google CSE borrows another site's public search ID, so it can stop without notice.
- **Update the image.** From the same addresses at the same time, DuckDuckGo answered 0 of 10 searches on 2026.12.16 and 9 of 10 on 2026.12.29.
- **To update,** copy the new `settings.yml.example` over yours (keep your `secret_key` and `contact_url`), then `docker compose pull && docker compose up -d`.

## v0.17.1 (2026-12-31)

**A fresh install could not call its model.** `openai` 3 moved from `httpx` to `httpx2` and refuses the `httpx.Timeout` this project passed, so every request that needs the model failed with `TypeError: Invalid timeout`. In Docker and over REST that showed as HTTP 500. Search on its own kept working.

- **Fixed:** the client now uses the SDK's own `Timeout`, which works with `openai` 2 and 3.
- **Who is affected:** anyone whose environment has `openai` 3. An environment that still has `openai` 2 works as before.
- **To update,** pull and restart. Docker users rebuild the image.

## v0.17.0 (2026-12-31)

**The `gptr-mcp` companion's configs named OpenAI models that shut down on 2027-01-14.** Every example used `gpt-4o` and `gpt-4o-mini`, and `social_openai` fell back to `gpt-4o` when no model was set. A config copied from an earlier release stops working on that day.

- **New models:** `gpt-6-luna` for `SOCIAL_OPENAI_MODEL`, `FAST_LLM` and `STRATEGIC_LLM`, `gpt-6.1-terra` for `SMART_LLM`. In a side-by-side test of three Reddit searches, `gpt-6-luna` found 17 to 26 links each, against 5 or 6 with `gpt-4o`, at lower token prices.
- **`social_openai` and `x_search` now install on GPT Researcher v3.9.1** instead of v3.5.0. The registry patch is remade for that tag and does not apply to v3.5.0. v3.9.1 needs Python 3.12.
- **GPT Researcher itself changed:** it picks relevant passages by keyword by default (`CONTEXT_FILTER=embeddings` keeps the old way), and it refuses private and local addresses unless `ALLOW_PRIVATE_URLS=true`.
- **To update,** follow [Upgrading from v0.16.0](companions/gptr-mcp/CUSTOM_RETRIEVERS.md#upgrading-from-v0160). Changing the models alone on v3.5.0 is not tested.

## v0.16.0 (2026-12-30)

**Reddit research had stopped returning comments, and did not say so.** The opt-in `social_openai` retriever read threads from the Arctic Shift archive, which Reddit cut off in December 2026. Every thread then fell back to a search snippet or was dropped.

- **Reddit threads are read live through [Monid](https://monid.ai)** with your own `MONID_API_KEY`, the key `x_search` already uses. Each thread gives its title, Reddit's comment count and up to about 25 comments with scores, for about $0.0005. A second source is asked when the first fails; it gives comments and scores only. A thread that cannot be read is named in the server log with the reason. `python -m gpt_researcher.retrievers.social_openai.reddit_resolver <thread URL>` checks a key.
- **This spends money if you already have a Monid key.** Reddit reads have their own cap (`REDDIT_MAX_CALLS_PER_WINDOW`, 60 per five minutes). `REDDIT_COMMENTS_ENABLED=false` turns them off, and so does an old `ARCTIC_SHIFT_ENABLED` that was off. The other `ARCTIC_SHIFT_*` variables are gone.
- **No key:** comments are not read. A thread comes back as its search snippet, marked as one, or is dropped, and the server logs an error.
- **`x_search` has a third source.** The first two failed together on 2026-12-30. The third is the most reliable and costs about $0.003 a search, so it is asked only when the first two leave a search unanswered. "No posts" is now believed once two sources agree.
- **Fewer double payments.** Callers asking the same thing at the same time share one lookup, results are kept for ten minutes and failures for one, and a failed status check no longer buys the same run again. A lookup that timed out may still be charged; asking again after that minute pays again.
- **`social_openai` drops X links.** They came without post text, so GPT Researcher opened them from your IP.
- **`quick_search` with an aggregated summary** now sees the text of Reddit threads and X posts; it used to get empty entries.
- **The comment header counts what is shown.** It used to claim up to 30 comments even when the length limit had cut most of them.
- **To update,** copy both retriever packages into your GPT Researcher install again: [Upgrading from v0.15.0](companions/gptr-mcp/CUSTOM_RETRIEVERS.md#upgrading-from-v0150).

## v0.15.0 (2026-12-22)

**`deep_research` had stopped searching X, and did not say so.** The opt-in `twitterapi` retriever called TwitterAPI.io, which closed on 2026-12-19. The retriever turned the HTTP 410 into an empty result.

- **New `x_search` retriever** in `companions/gptr-mcp/retrievers/`. It searches X through [Monid](https://monid.ai) with your own `MONID_API_KEY`, and asks a second source when the first fails or finds nothing. `python -m gpt_researcher.retrievers.x_search.x_search "query"` checks a key and names the reason when a search fails.
- **Breaking for users of the old retriever.** Rename `twitterapi` to `x_search` in `RETRIEVER` and set `MONID_API_KEY`. GPT Researcher replaces the whole retriever list with Tavily when it meets an unknown name, so an old config switches the other retrievers off too. The `TWITTERAPI_*` variables, reply enrichment and multi-page searches are gone. Steps: [Upgrading from `twitterapi`](companions/gptr-mcp/CUSTOM_RETRIEVERS.md#upgrading-from-twitterapi).
- **Docs corrected.** Listing `x.com` in `SOCIAL_OPENAI_DOMAINS` when you have no X key is no longer suggested: it returned bare links, never post text. The guide now says that web retrievers such as Tavily can still return X and Reddit links, which GPT Researcher opens from your IP. Its quick path now installs the pinned v3.5.0 tag first; the registry patch never applied to the PyPI packages it assumed.
- **`install.sh` works again without arguments.** It checked out `main` from upstream `gptr-mcp`, whose only branch is `master`, and stopped there.

**Companion SearXNG config re-validated against upstream 2026.12.16.** Config, docs and two docstrings only; no behaviour change.

Upstream SearXNG changed three things since 2026.9.30 that the bundled `companions/searxng/settings.yml.example` relied on:

- **Scraped Brave is gone from `general`.** Upstream ships the Brave-web engine `disabled: true` from 2026.11 because its result links now use a URL-cloaking scheme (searxng #6971, #6967). It is dropped from `keep_only` and the `engines:` block. Brave results still reach the fusion through Brave's official API connector (`RESEARCH_BRAVE_API_KEY`), which is unaffected.
- **`ayo` added to `general`.** Upstream added it in June 2026 and rewrote it in November with a dedicated Anubis solver; it still ships `inactive: true` because the site sits behind that proof-of-work. The image's solver passes it, and it returned results on every test query from a residential connection. Weight 3, timeout 5 s.
- **`general.contact_url` is now required for Wikipedia and Wikidata.** From 2026.11 both engines refuse to load without it (searxng #6870), and the value goes into the User-Agent of every Wikimedia request. The example keeps `false` (both engines stay off until you set it) and documents what Wikidata's query service accepted in testing: a real `mailto:` address and an https URL both passed; a postal address and a `mailto:` at the reserved example.org domain both got 403.

Also: the image-version note now lists the fixes included in 2026.12.16 (DuckDuckGo Firefox impersonation with a cached vqd token, #6946/#6979, and Wikimedia User-Agents, #6870, merged in November; Accept-Language, #7027, in December) and recommends pinning a dated tag over `latest`. The removed-engines note records Google's 2026-12-16 "Sign in to continue" page past result 30, which caps even a working `google` engine at three pages. `keep_only` was checked against the 2026.12.16 engine registry: no listed name is missing. The README category table, the `vertical_search` tool description (`src/mcp_server.py`), the `src/search/verticals.py` docstring and `docs/reference/mcp-tools.md` now list the same `general` engines.

## v0.14.0 (2026-09-30)

**The SearXNG connector pinned every query to five named engines, and never asked for the categories that still answer.**

`RESEARCH_SEARXNG_ENGINES` defaulted to `brave,duckduckgo,startpage,mojeek,wikipedia`, and the connector sent it as `engines=` on every call. An explicit engines list overrides the instance's own `disabled:` flags, so the instance could not route around a failing engine — and two of the five now ship `inactive: true` upstream (`startpage` answers only after a proof-of-work challenge since searxng PR #6669; `mojeek` served "unusual traffic" pages at HTTP 200 on the test network, which parse as a clean zero). The connector also only ever asked for `general`. The companion config's science, IT and video engines — most of them API-backed, so they keep answering when scraped general engines are CAPTCHA'd — were never queried.

`RESEARCH_SEARXNG_ENGINES` now defaults to empty, and no `engines=` parameter is sent unless you set one: the instance's settings decide the engines for each category. The connector gains **vertical lanes**. `search`, `research` and `discover` query `general` on every call and add at most ONE second SearXNG list from `science`, `it` or `videos`, fused beside it by RRF as `searxng:<category>`:

| Focus mode | Lane |
|---|---|
| `academic` | `science` |
| `debugging`, `documentation` | `it` |
| `tutorial` | `videos` |
| `general` | none — the general lane only |
| `comparison`, `news`, or none given | keyword heuristic (paper / arXiv / DOI → science; error / traceback / crash → it; video / tutorial / how-to → videos; else none) |

`RESEARCH_SEARXNG_VERTICAL_ROUTING=false` turns lanes off. The MCP `search` tool takes an optional `focus_mode` (appended after the key parameter, so no positional caller shifts); REST `/search` takes the same field; `/research` and `/discover` route from their `focus_mode`. The MCP `discover` tool's `focus_mode` now defaults to none, so an explicit `general` can mean "general web only"; discovery itself treats none as `general`.

**A lane runs only for a category the instance confirms.** SearXNG answers a category it does not define from its default categories, with no error, and labels each result with its engine's *primary* category rather than the requested one — so result labels cannot tell a real `science` answer from a fallback. The instance's `/config` endpoint can: it lists every engine with its categories and enabled flag. The server reads it once per host (cached ten minutes; a failed or malformed read is retried after one, and never reported as "category missing") and adds a lane only for a category with an enabled engine there. The read runs beside the other connectors' searches, shared by every search that asks while it is in flight, so a slow `/config` delays only the lane. A confirmed category is still not proof that the request gets it — a locked `categories` preference on the instance, or a `!bang` in the query, makes SearXNG answer from other engines — so a lane keeps only results that an engine of its category returned. An `engines=` pin is never sent on a lane — SearXNG adds named engines to the requested category, so a pinned lane would carry general results. And because a lane is the same instance as the base list, a URL both return is kept in the base list only instead of being boosted as if two providers had agreed; the dropped entry leaves its rank empty, so the lane results after it are not promoted.

**A seventh tool, `vertical_search`,** queries one category directly — `videos`, `science`, `it`, `docs`, `packages` or `general` — with no LLM call and no search-API quota. Its footer names the engines the instance reported as failing on that call (`unresponsive_engines`, the only degradation signal SearXNG gives, since it answers HTTP 200 regardless). A category with no enabled engine is not queried, and the tool says so; when `/config` cannot be read it queries anyway and marks the results as unverified. `science`, `it` and `videos` are stock SearXNG categories; `docs` and `packages` come from the bundled companion config. It applies the same engine check as a lane and counts what it drops (`off_category_results` on REST, a footer line on MCP). The tool ships on every surface: stdio MCP, `POST /api/v1/vertical-search` (with `category_status: supported | missing | unknown`), and the HTTP MCP transport.

**Surface parity, enforced.** A new test asserts that the HTTP MCP tool set equals the stdio one and that their shared inputs and enums match. Writing it exposed a pre-existing defect: `/discover` took a union request body (`DiscoverRequest | DiscoverRequestEnhanced`), which `fastapi_mcp` cannot flatten, so the HTTP MCP `discover` tool advertised **no parameters at all** — not even `query`. The route now takes `DiscoverRequestEnhanced`, a superset of the plain model with identical defaults, so REST callers see no change. `/discover` also gains `focus_mode` (it was documented but silently dropped) and now applies its `connectors` filter to every search discovery runs (it was accepted and ignored).

**Parallel Search joins as a fifth connector** (`src/connectors/parallel.py`, `RESEARCH_PARALLEL_API_KEY`), optional like the other keyed connectors: Parallel's own web index over a keyed API, returning LLM-oriented excerpts, so like Brave it cannot be served a CAPTCHA. Two cost traps are handled in the connector rather than left to configuration. The API bills `advanced` mode ($5 per 1,000 requests as of 2026-09) when `mode` is omitted, so the connector always sends `RESEARCH_PARALLEL_MODE` (default `fast`, $1 per 1,000; an unknown value falls back to `fast`). Ten results are in the base price and each extra bills, so `max_results` is capped at `RESEARCH_PARALLEL_MAX_RESULTS` (default 10) — a cap per request, not on requests: `discover` runs several searches, and each is one billed request. A `402` (no credit) pauses the connector for an hour and a `429` for a minute, per API key, so a fused search does not pay a failing round trip on every call; error logs carry the status only, never the response body. `SECURITY.md` now lists Brave and Parallel among the providers that receive your queries.

The connector doctor (`GET /api/v1/health/connectors`) now reports Brave and Parallel. **Brave had been missing since it shipped in v0.10.0**, so its liveness was never probed.

**Cache keys.** REST `/search` was keyed on `top_k` alone — which also meant two requests differing only in their `connectors` filter shared one entry. The key is now versioned (`SEARCH_CACHE_VERSION = "2"`) and carries `top_k`, the connector filter (as a set, encoded so no two filters share a key), `focus_mode` and the vertical-routing switch; every pre-0.14 entry misses once. The `connectors` field of `/search`, `/research` and `/discover` now accepts only real connector names (`searxng`, `tavily`, `linkup`, `brave`, `parallel`) and answers anything else with `422`. Before, an unknown name matched no connector and returned an empty result — and `connectors: ["*"]` cached that empty result under the key of an unfiltered request, which then served it to every unfiltered caller. `DISCOVER_CACHE_VERSION` moves 2 → 3 because the fused source set behind discovery changed for an unchanged key; the discover key also gains the connector filter and the routing switch. MCP `synthesize` keys on the sources it is given and is unaffected.

**Companion config re-cut.** `companions/searxng/settings.yml.example` is re-validated against SearXNG 2026.9.30 and organised by category: general (DuckDuckGo, Brave, Wikipedia, Wikidata) · science (arXiv, Google Scholar, Semantic Scholar, OpenAlex, PubMed, Crossref) · it (Stack Overflow, Ask Ubuntu, Super User, GitHub, Hacker News) · videos (YouTube) · docs (MDN, Microsoft Learn, Arch Linux wiki) · packages (PyPI, npm, crates.io, pkg.go.dev, Docker Hub, Hugging Face). MDN and Microsoft Learn moved out of `it` — they keyword-match across languages (a Python `httpx` question drew JavaScript and Azure pages) — and registry engines moved out of `it` for the same reason. Engine suspensions revert to upstream's defaults (1 h CAPTCHA, 15 days Cloudflare CAPTCHA); shorter overrides re-probe a blocked engine every few minutes. `pool_maxsize` and `keepalive_expiry` are gone: they were httpx settings, and from 2026.9.x the image makes outgoing requests through curl_cffi with browser TLS impersonation. That switch matters. On a residential test connection the 2026.8.1 image drew a DuckDuckGo CAPTCHA and a Brave rate limit on the first query, while 2026.9.30 returned results from both — same IP, same query — so some blocks that read as IP reputation are TLS fingerprinting. Dropped engines (startpage, mojeek, bing, qwant, wolframalpha, openairepublications, google news) move to a commented re-enable block with the reason for each. Two upstream facts are corrected: `aol` is absent from the 2026.9.30 registry, and `google` (web) is registered there but ships `disabled: true` — v0.9.1 found it absent from 2026.8.1. The file booted on SearXNG 2026.9.30 with all six categories answering.

**Docs.** `docs/concepts/focus-modes.md` described focus modes overriding each connector's engine selection and adjusting recency weights and domain boosts; no code did any of that. It now documents what they do: pick the SearXNG lane, toggle query expansion in the MCP `discover` tool, and mark gap categories. Tool counts move from six to seven across the README, `SKILL.md`, the guides and the references; connector lists gain Brave (missing from several since v0.10.0) and Parallel; the env tables, `.env.example`, `docker-compose.yml`, `CLAUDE.md` / `AGENTS.md` (byte-identical) and the bundled `research-workflow` skill are updated; `docs/troubleshooting.md` gains rows for the httpx-era CAPTCHA pattern, a missing category, an unreadable `/config`, and results dropped as off-category. The Exa fallback for a single category now names `category="research paper"` for science and no category otherwise — Exa has none for videos, IT, docs or packages.

103 new bug-first tests. `tests/test_search_verticals.py` (102) covers lane routing, what the connector sends, `/config` capability (supported, missing, unknown, malformed), the shared `/config` read (concurrent callers, a cancelled waiter, a read on a second event loop, a newer read landing between an older read's check and its write), the engine check (a locked-category answer, a `!bang`, merged results, `general` included), rank holes in the fusion, the Parallel request shape and per-key backoff, both `vertical_search` surfaces, focus-mode propagation through every tool, `422` on unknown connector names, cache keys, and HTTP-MCP ↔ stdio parity; `tests/test_fusion.py` gains the hole test. `tests/test_cache.py` now asserts the exact seven-tool registry and `tests/test_connector_health.py` the five-connector doctor set; `tests/test_e2e.py`'s unknown-connector test asserts `422` where it asserted an empty `200`. The concurrency tests were mutation-checked — each fails with its guard removed.

The design was adversarially reviewed to closure across five turns in codex session `01a0f140` — 19 findings folded (9, 6, 3, 1, 0), including Highs where an `engines=` pin leaked general results into every lane, where result labels were taken as proof of a category, where a category listed in `/config` was taken as proof a request gets it, and where `connectors: ["*"]` cached an empty result under the unfiltered key — cleared verbatim "Zero remaining findings — ship as is." Against a live SearXNG 2026.9.30 instance, `/config` parsed into all six categories; `science`, `videos`, `it`, `docs` and `packages` each kept 10 of 10 results; `!ddg` on the `science` vertical kept 0 and dropped 10; an automatic search added `searxng:science`, and `focus_mode="general"` added nothing.

Full sweep: 1001 pass / 53 skip / 0 fail on both `main` and `local-inference`.

**Behaviour change / migration.** SearXNG now uses the instance's engines for each category instead of the five-engine pin — set `RESEARCH_SEARXNG_ENGINES=brave,duckduckgo,startpage,mojeek,wikipedia` to restore it on the general lane. Fused result sets change when a lane fires, and `connectors_used` / the MCP trailer can carry `searxng:<category>` — lanes never appear under `configured:`. Set `RESEARCH_SEARXNG_VERTICAL_ROUTING=false`, or pass `focus_mode="general"`, for the pre-0.14 single-list behaviour. An MCP `discover` caller that passed `focus_mode="general"` explicitly now gets the general lane only. A REST `connectors` list with an unknown name now fails with `422` instead of returning an empty result. Parallel changes nothing until a key is set.

MINOR (0.13.x → 0.14.0): a new tool on every surface, a changed default in `RESEARCH_SEARXNG_ENGINES`, new settings, lane routing on by default, a new `/discover` request field and body model, validated `connectors` names (`422`), and two cache-key changes are consumer-visible contract. Citation shapes, the verifier gates, the relevance gate and the synthesis cache key are untouched. Applied to `main` and `local-inference` in parity.

## v0.13.0 (2026-08-18)

**A long synthesis was indistinguishable from a hung connection, so clients killed it mid-flight.**

The server emitted nothing while it worked. MCP clients typically run two deadlines on a tool call —
a hard wall-clock cap that progress notifications do not extend, and an idle cap that a notification
does reset — so a synthesis that reported nothing ran the idle timer uninterrupted for its whole
duration. The client gave up first. Because it gave up mid-call, this server never reached the point
of reporting a failure either: the caller saw a bare transport abort with no diagnosis, and a retry
of the identical request would often succeed in seconds.

The five tools that make an LLM call — `research`, `ask`, `discover`, `synthesize`, `reason` — now
emit `notifications/progress` when the client sends a `progressToken`: an opening notification, one
on either side of every model call, and a `model call still running` heartbeat every
`RESEARCH_PROGRESS_HEARTBEAT_INTERVAL` seconds (default 30) while a call is in flight. `search` is
deliberately excluded — it makes no LLM call, so it would emit an opening notification and then
nothing, which is more misleading than silence.

The heartbeat is the part that matters. Notifications on either side of a call cannot subdivide the
call itself, and a non-streaming completion is silent for its entire duration — on a slow endpoint
that single call *is* the whole exposure.

Instrumentation lives in `llm_client.chat_completion` rather than in the tools, because every
**server-owned** LLM call — MCP tools, REST routes and the synthesis engine — reaches the SDK
through that one method. Progress therefore also covers per-source concurrent work, which the tool
layer cannot see.

The exception, stated rather than implied: `SynthesisEngine` lets a caller inject a replacement
client, and an injected client bypasses the wrapper entirely. Library code that supplies its own
client gets neither progress notifications nor `RESEARCH_LLM_WALL_CLOCK_CAP`.

> **stdio transport only.** The HTTP MCP surface at `/mcp` is served by `FastApiMCP`, which forwards
> tool calls into the REST routes and does not run the progress adapter. Those calls emit no
> progress notifications. Documented in
> [`docs/reference/mcp-tools.md`](docs/reference/mcp-tools.md#progress-notifications) and
> [`docs/guides/setup-rest.md`](docs/guides/setup-rest.md); an adapter for that transport is a
> follow-up.

Two new knobs, both off or inert by default:

- `RESEARCH_LLM_WALL_CLOCK_CAP` (default `0`, disabled) — an absolute ceiling in seconds for one
  model call including the SDK's retry chain. It is a **server-wide resource policy**, applying
  uniformly across MCP, REST and library calls **that go through the project's client wrapper** — a
  caller-dependent ceiling would mean identical work timing out on one surface and not another. An
  injected client is the one exception, as above. It is off by default because the right ceiling depends
  on the endpoint: a hosted model's generation time is bounded, a slow local server's is not, and a
  ceiling that kills healthy local generation is a worse failure than having none. `480` is a
  reasonable starting profile for a hosted endpoint.
- `RESEARCH_PROGRESS_SEND_TIMEOUT` (default `10`) — bounds a single notification. The reporter holds
  its serialization lock across the send, so a transport that *hangs* rather than errors would
  otherwise block every concurrent call, turning the reporting machinery into the stall it exists to
  prevent.

`RESEARCH_LLM_MAX_RETRIES` also arrives in this release, defaulting to the OpenAI SDK's own `2` so
behaviour is unchanged. It exposes a count that was previously unreachable without editing source.
The SDK retries read-timeouts exactly as it retries 429s, so the count multiplies
`RESEARCH_LLM_TIMEOUT`: one stalled connection costs roughly `(retries + 1) x timeout` of silent
retrying. Lowering it shortens that stall **and gives up a recovery attempt** — a request whose first
attempts time out and whose last succeeds works today and fails at `0` — so it is opt-in rather than
tightened by default.

`RESEARCH_LLM_TIMEOUT`'s documentation is corrected while nearby: it is an httpx **operation**
timeout, not a wall-clock bound on the call. httpx reapplies the read timeout to every individual
network read, so a slowly-trickling response outlasts it, and the SDK sleeps between retries outside
those windows. `RESEARCH_LLM_WALL_CLOCK_CAP` is the setting that actually bounds a call.

**Behaviour change:** clients that send a `progressToken` now receive notifications where previously
they received none. Clients that do not send one are unaffected — `Context.report_progress` no-ops
without a token. No default timeout, retry count or model selection changes in this release.

## v0.12.0 (2026-08-05)

**A markdown-heavy model could lose its entire contradiction list to formatting, and the warning said the parser broke when it hadn't.**

Three of four `contracrow` passes reported "contradiction detection could not be parsed — contradictions
may exist but were not surfaced". The preset's whole purpose is surfacing disagreement, so it was
silently losing its reason to exist, and the failure was visible only to someone reading the verifier
notes.

The cause was not the v0.3.3 budget starvation this resembles. `_parse_contradictions` derived each
field key from the raw text left of the first colon, so any decoration on a label produced a key that
matched nothing — `**TOPIC:**` → `**TOPIC`, `1. TOPIC:` → `1. TOPIC`, `- TOPIC:` → `- TOPIC`,
`| TOPIC: |` → `| TOPIC`. Every field of an otherwise valid block came back empty, the topic/position
guard dropped the block, and `detect()` reported `parse_failed=True` on a good response. The detection
prompt never forbade decoration, so the model was not misbehaving — the deployed model had changed.
Probing the real parser with eight realistic shapes, plain / preamble+plain / fenced-code parsed while
bold / numbered / bulleted / table all failed.

`_normalize_field_key` now strips emphasis, inline code, list markers, numbering, headings, blockquotes
and table pipes from both ends of a label before matching (internal underscores survive, so
`POSITION_A` is unharmed), `_normalize_field_value` strips the emphasis a bold label leaves at the head
of its value, and the field map is restricted to the seven labels the prompt asks for. The block gate is
now the presence of a parsed `TOPIC` rather than a literal `"TOPIC:"` substring, which `**TOPIC**: x`
does not contain. The prompt additionally tells the model to write labels bare — belt and braces; the
parser does not depend on it.

Two further defects in the same path. A model that correctly found nothing and said so in prose, without
the literal `NO_CONTRADICTIONS` token, also reported `parse_failed=True` — so the warning could not
distinguish "the parser choked" from "there genuinely were no contradictions". `detect()` now reads both
signals before deciding: parsed blocks and a standalone sentinel line. `no_structured_output`
distinguishes a response that never attempted the format from one whose format could not be read, and
`ambiguous_output` marks a response carrying findings **and** a "no contradictions" declaration —
findings retained, flagged unconfirmed, because neither signal may override the other silently. The
sentinel is matched only as a standalone line: an unanchored search also matches "There are no
contradictions in the dates. However, source 1 says 10 while source 2 says 20", which would report a
real disagreement as clean. A block echoing the prompt's own `TOPIC: [what they disagree about]`
placeholder back is dropped, matched against that exact field's placeholder only — `[API availability]`
and `[RFC 9110]` are ordinary topics, and so is `[source number]`, which belongs to a different field.

70 new bug-first tests in `tests/test_contradiction_parse_normalization.py`: fourteen label shapes,
mixed decoration within one block, multi-block, the sentinel variants and the prose near-misses that
must NOT read as clean, bracketed-topic regressions, the echo guard, a drift test asserting the
placeholder table still matches the prompt verbatim, and four tests calling `verify_synthesis_output`
directly so an inverted or unwired warning branch cannot pass.

MINOR (0.11.2 → 0.12.0): the contradiction detector's observable output changes. Responses that
previously reported `parse_failed` now yield findings, the parse-failure soft warning splits into two
distinct strings, and a third self-contradiction warning is new — consumers keying on the old wording
must update. `ContradictionDetectionResult` gains two defaulted fields. The six MCP tool names and
surfaces, REST shapes, `[N]` citation contract, preset thresholds and cache keys are untouched.
Adversarially reviewed to closure across five turns in codex session `019f32a9` — nine findings folded,
including a High where the loose sentinel would have read a stated disagreement as clean — cleared
verbatim "Zero remaining findings — ship as is."

Full sweep: 855 pass / 53 skip / 0 fail on both `main` and `local-inference`. Applied to `main` and
`local-inference` in parity.

## v0.11.2 (2026-08-04)

**`s.jina.ai` reports an empty SERP as an error; the bundled Jina companion now says "no results" instead of "Search failed".**

An agent tool-health report flagged a `parallel_search_web` query as degraded over an HTTP 422. Probed
directly, that 422 is `s.jina.ai`'s zero-results contract: an empty SERP comes back as
`AssertionFailureError` / status 42206 (`No search results available for query …`) rather than an empty
`data` array — deterministic, and in practice reached mainly through a long exact-phrase quote, since an
unquoted query fuzzy-matches to something. A semantically valid "nothing matched" answer therefore
rendered as a tool failure, and health scanners mislabeled it degradation.

`companions/jina-mcp/mcp_server.py` now carries the raw HTTP evidence through its failure path — a
`_Failure(str)` subclass adds `status` + `body` to the diagnosed text with zero caller ripple — and
`_search_web` classifies the full signature (HTTP 422 **and** parsed-object `status == 42206` **and**
`name == "AssertionFailureError"` **and** the message) as a benign `No results for …` line with a
broaden-the-query hint. The classifier fails closed: truncated bodies, valid-but-non-object JSON
(`null`, `[]`), other 422s, and 401/402 bodies that merely echo the phrase all keep today's full
`Search failed` diagnostic. 19 regression tests (`tests/test_jina_companion_zero_results.py`) cover that
matrix, including a mixed parallel batch with input order preserved. The companion README documents the
contract, and the bundled `skills/research-workflow/SKILL.md` gains the scoped health-classifier
exclusions (trigger rules, recovery tree, and a dated note beside the 2026-08-03 incident lessons) so
subagents stop flagging tool health on this signature alone. `CLAUDE.md` / `AGENTS.md` carry the same
lesson in the pasteable instruction block, kept byte-identical per branch.

PATCH (0.11.1 → 0.11.2): companion behavior fix plus docs; the parent server's six MCP tools, verifier
gates, citation shapes, and cache keys are untouched, and no Python source under `src/` changed. Design
adversarially reviewed to closure (three findings plus one classifier crash bug folded) in codex session
`019fc995` turns 8-10, cleared verbatim "Zero remaining findings — ship as is."

Full sweep: 785 pass / 53 skip / 0 fail on both `main` and `local-inference`. Applied to `main` and
`local-inference` in parity.

## v0.11.1 (2026-08-04)

**On a reasoning model, every structured discovery/outline stage could silently parse garbage — or crash.**

A reasoning model spends output tokens on chain-of-thought before its answer. Under a flat per-stage
budget the chain-of-thought consumes the whole budget, `content` comes back empty or truncated, and the
stage either handed a reasoning trace to its parser (`LENIENT` extraction) or accepted wrong-shaped
text: the outline parser took any 2-8 non-`#` lines as section headings (measured on GLM-5.2: 8
chain-of-thought fragments became the outline), the critique matched `NO_ISSUES` as a substring, gap
parsing had no valid "no gaps" representation, source scoring silently default-filled every unparsed
source, and expansion counted zero parsed variants as success. Patch release; two additive public
fields (`DiscoverResponse.degradations`, `ScoredSourceSchema.scoring_status`), no signature or env-var
changes. Design locked by a 7-turn adversarial DESIGN review (codex session `019fc995`, cleared
verbatim "Zero remaining findings — ship as is").

### Two pre-existing live bugs fixed first

- **`Explorer.discover()` raised `AttributeError` on any gap-filling round with a non-empty gap
  list**: it read `fill_result.new_sources` / `.gaps_filled`, but `GapFillingResult`'s fields are
  `merged_sources` / `gaps_addressed`. REST defaults `fill_gaps=True` and supplies a `GapFiller`, so
  any `/discover` that reached gap-filling with detected gaps crashed before scoring — masked whenever
  the gap parse returned empty, i.e. masked by the very starvation defect this release fixes.
- **The original query was searched twice and a generated expansion variant discarded**:
  `ExpandedQuery.variants` includes the original first (public contract) and `_gather_sources` seeds
  the original itself, so `N=3` executed original·original·v1·v2. Explorer now selects
  case-fold-distinct non-original variants; an e2e test asserts the aggregator receives the original
  exactly once across the complete, partial, and heuristic-fallback expansion paths.

### The repair: three layers per stage

1. **Reasoning-aware budgets** at every stage's operation boundary via the existing
   `derive_effective_budget` helper (bases unchanged: outline 300, critique 500, landscape 500, gaps
   800, scoring 1500, expansion 500, preview 200). Non-reasoning models are unaffected. `"glm"` and
   `"gemma"` join `_REASONING_MODEL_MARKERS`, and GLM-5.2 gets a `MODEL_CONTEXT_WINDOWS` entry (1M) so
   a GLM deployment is no longer budgeted as an unknown 32K model. The budget decisions were gated on
   measurement: `scripts/instrument_stage_budgets.py` (new, live-LLM) runs every stage's production
   prompt at its production budget and reports finish_reason / usage / extraction / parse outcome /
   latency / fallback frequency — its first run showed critique, landscape, gaps, expansion, and the
   preview truncating on 100% of calls (scoring 33%) at the old flat budgets on GLM-5.2, and 0%
   after the change, with actual usage ~600-1800 tokens per call.
2. **`PARSE_REQUIRED` extraction** for every parsed stage. The user-facing preview (never parsed) uses
   `FINAL_ANSWER` with a new `retry_on_truncation=False` knob on `call_with_extraction`: a truncated
   preview reports "Synthesis preview unavailable." instead of escalating to a full-ceiling retry.
3. **Structural record grammars with named failure states** — the load-bearing layer, because
   `PARSE_REQUIRED` only rejects reasoning-only/truncated responses and any other string still reaches
   the parser. Outline: exactly 3-6 `SECTION: <heading>` records, unique, length-bounded. Critique:
   whole-response `NO_ISSUES` or only `ISSUE: <text>` records; an unusable critique is
   `parse_failed=True` — never a silent `issues=[]`, which would skip the refine pass — and triggers
   exactly one general refinement on a synthetic issue (an explicit `max_refinement_rounds=0` still
   wins). Landscape: exactly one each of the four records, `NONE` for a legitimately-empty optional
   category. Gaps: complete blocks with `IMPORTANCE`/`SEARCH` constrained, plus a new whole-response
   `NO_GAPS` sentinel. Scoring: records keyed by injected `SOURCE_INDEX` (never URL echo), exact
   duplicate-free coverage of the first `SCORING_LIMIT` (15) sources; relevance stays computed from
   retrieval score × validated gap coverage × priority, never model-authored; a rejected parse keeps
   retrieval order with one degradation and is not cached, and deep-dive recommendations never top up
   from fallback-scored sources. Expansion: exactly-N distinct variants (case-folded, distinct from
   the original), fewer-than-N is recorded partial success, zero is a rejection, and the heuristic
   expander now runs on a blank response, not only on a transport exception.

### Degradations are first-class and never cached

A shared `StageDegradation` record (`src/degradation.py`) carries stage, primary code
(`truncated` > `reasoning_only` > `malformed` > `empty`, plus `partial` and `transport_error`),
`parse_failed`, `fallback_used`, a sanitized message, structured secondary flags, and the raw
`finish_reason`. It rides on `OutlinedSynthesis`, `DiscoveryResult`, and `ExpandedQuery`, and
propagates everywhere: verifier `soft_warnings`, machine-readable `VerdictWarning`s, a new
`diagnostics.stage_degradations` slot, `DiscoverResponse.degradations`, and a ⚠️ footer on MCP
`discover` output. Degraded results are not cached: synthesis via `finalize_synthesis`'s
`cache_eligible` (set explicitly; ordinary advisory warnings still cache), discovery via an explicit
skip. `SYNTH_CACHE_VERSION` bumps 6→7 (outline/critique output changes for an unchanged key), and
discovery keys are now versioned at all (`DISCOVER_CACHE_VERSION` v2) carrying the model and every
behaviour dimension — the old key held only `focus_mode` + `identify_gaps`.

### Tests

120 new regression tests (119 + 1 deliberate skip) across six files — per stage: mocked
reasoning-only, mocked truncated-but-non-empty (a distinct extraction path), and mocked
plausible-but-wrong-shape, asserting the explicit failure state and the deterministic fallback. Full
sweep: 766 pass / 53 skip / 0 fail on both `main` and `local-inference`.

### What did not change

The deterministic relevance formula and scorer contract; Explorer's fail-hard transport boundary for
structured stages (the optional preview deliberately catches transport errors and reports
unavailable); every budget base; `ExpandedQuery`'s original-first contract; preset thresholds; the
`[N]` citation contract; all `RESEARCH_*` environment variables.

Applied to `main` and `local-inference` in parity.

---

## v0.11.0 (2026-08-04)

**The result cache never worked in Docker, and said nothing about it.**

`docker-compose.yml` mounts a named volume at `/tmp/research_cache`. Docker creates a named volume
**root-owned** unless the image already has a directory at that path to seed ownership from — and the
container runs as `researcher` (uid 1000). So every `cache.set` raised `PermissionError`, and
`except (TypeError, OSError): pass` swallowed it. No error, no log line, no wrong answer: just a cache
that stored nothing while looking healthy, and a full LLM round-trip for every repeated request.

Found on a deployment whose cache volume had **0 entries after 7 months**.

Three changes:

- **`Dockerfile`** pre-creates `/tmp/research_cache` owned by `researcher` before dropping to `USER`. A
  fresh named volume seeds its ownership from the image, so new deployments are correct with no action.
- **`src/cache/__init__.py`** splits the two failure classes that were conflated. `TypeError` (a
  genuinely non-serializable result) still passes silently — correct, nothing to configure. `OSError`
  now logs a one-time `WARNING` naming the cause, the uid, and both remedies. The latch keeps it to one
  line, not one per request.
- **`docs/troubleshooting.md`** gains a "Cache never hits (Docker)" section: a one-command probe, the
  recreate and in-place-chown fixes, and a verification loop. Cross-linked from the performance table
  and the `CLAUDE.md`/`AGENTS.md` troubleshooting matrix.

**Existing deployments need one manual step** — an image change cannot re-own a volume that already
exists. Either `docker volume rm <project>_research_cache` and let it be recreated, or chown its
mountpoint to `1000:1000`. The cache is ephemeral by design, so nothing is lost either way.

MINOR, not patch: results that were always freshly computed are now genuinely served from cache within
their TTL. That is a real behavioural change for anyone who has been running without one, even though
the intent was always for the cache to work.

Structurally-failed syntheses remain **excluded** from the cache — a `# Synthesis verification FAILED`
response re-runs next call instead of being pinned for the full TTL.

**Also fixes the Docker build itself, which was broken on both published branches.** `pyproject.toml`
declares `readme = "README.md"`, so the build backend needs that file present at install time — but
`.dockerignore` excluded it via `*.md`, and `docker build` failed at `uv pip install -e .`. Two lines
(`COPY pyproject.toml README.md ./`, `!README.md`) restore it. Bundled here because the cache fix is
unreachable without it: you cannot hit a cache bug in an image that will not build.

Applied to `main` and `local-inference` in parity.

## v0.10.4 (2026-08-03)

Third and final pass on the same stale claim. v0.10.2 fixed eight files, v0.10.3 found two more, and a deliberately over-broad sweep found five instances left: four table cells reading ``Jina `site:` (broken upstream)`` in a **second** tool-selection matrix further down `skills/research-workflow/SKILL.md` — a table distinct from the one v0.10.2 corrected — plus one line in `docs/guides/free-tier-strategy.md`.

All now read ``Jina `site` (single domain only)``, which is the real distinction: Exa's `includeDomains` takes a list, Jina's `site` takes one domain. That reason does not expire.

**The pattern across all three passes is the finding.** Each sweep was built from the wording of the files already fixed, so each one found the instances that shared that wording and missed the rest. Three roundtrips for one claim. The reliable method is to grep for the *entity plus a negative-sentiment window* (`Jina.{0,20}site.{0,20}(broken|500|dead)`) rather than any remembered sentence, and to accept that the first two passes will look complete when they are not.

Docs only — PATCH. Applied to `main` and `local-inference` in parity.

## v0.10.3 (2026-08-03)

Completes v0.10.2. That release corrected the stale "site-restricted Jina search is broken" claim in eight files; a wider sweep found two more that phrase it differently and so escaped the first pass — `docs/concepts/fallback-chains.md` (an inline comment in the LinkedIn fallback chain) and `companions/gptr-mcp/README.md`.

Both now say what the others say: prefer Exa's `includeDomains` because it is a real multi-domain filter, while Jina's `site` argument works and takes a single domain. The recommendation is unchanged — only its justification, which is now a capability argument rather than a claim that Jina is broken.

Worth noting for anyone auditing similar claims: a grep for the exact phrasing used in the main routing docs found eight of ten files. The two stragglers said "returns HTTP 500 upstream" and "site-restricted Jina search returns HTTP 500" inside a code comment and a prose aside. **Search for the claim, not for the sentence.**

Docs only — PATCH. Applied to `main` and `local-inference` in parity.

## v0.10.2 (2026-08-03)

**Corrects v0.10.1.** That release described the Jina `search_web` fault as a standing property of the tool. It was not — it was a live upstream incident, and it has cleared.

Retested the same evening after an MCP restart. Every query v0.10.1 cites as broken now returns correct results: `retrieval augmented generation evaluation benchmarks` returns IEEE, arXiv, EvidentlyAI, NVIDIA and IBM RAG-benchmark sources rather than dictionary definitions; `vLLM versus SGLang inference throughput comparison` returns six relevant results that all mention SGLang; `Claude API prompt caching` returns the official prompt-caching documentation. A control query never previously tested returned correctly too. Site-restricted search recovered in the same window — `site=github.com` now returns on-domain relevant results, so the `jina-ai/reader#1258` HTTP 500 has also resolved. No key rotation was performed at any point.

Both faults almost certainly belonged to the same server-side incident window as the `svip.jina.ai` credit gate documented in v0.8.0.

The methodological point is the one worth carrying: during the incident, reordering the query, leading with a distinctive term and phrase-quoting all failed, and that was read as proof of a permanent ranking defect. It is not proof of anything — a live outage produces exactly that signature. **The absence of a query-rewriting workaround does not distinguish a permanent defect from a current outage.** Only a retest separates them.

`skills/research-workflow/SKILL.md` replaces the defect note with an incident note carrying that lesson, restores Jina `search_web` as a healthy fallback, and lifts the blanket ban on its `site` argument. General web stays on `mcp__gigaxity-deep-research__search`, now stated on its actual merit — four RRF-fused sources with content snippets at zero LLM tokens, with Brave as a keyed API that cannot be CAPTCHA'd — rather than as a workaround for a broken tool. `companions/jina-mcp/mcp_server.py` drops the `site` docstring's claim of a permanent upstream failure.

Nothing in v0.9.0 through v0.10.0 is affected: the SearXNG `keep_only` rebuild, the removal of Bing, and the Brave connector were each measured independently of Jina and stand unchanged.

Docs only — PATCH. Applied to `main` and `local-inference` in parity.

## v0.10.1 (2026-08-03)

Routing fix in the bundled `skills/research-workflow/SKILL.md` — no code change. The skill still named `mcp__jina__search_web` as the primary for general web search, and as the fallback for company info and date-bounded news. That routes agents at a tool which, measured the same day, does not return search results for multi-term queries: `s.jina.ai` locks onto one term and serves that term's popular or navigational pages, discarding the rest of the intent, at HTTP 200 with no error field. `Claude API prompt caching` returned claude.com and "Download Claude" with nothing about caching; `retrieval augmented generation evaluation benchmarks` returned four dictionary definitions of "retrieval"; `vLLM versus SGLang inference throughput comparison` returned six vLLM pages, none of which mention SGLang.

General web now routes to `mcp__gigaxity-deep-research__search` — four connectors RRF-fused at zero LLM tokens, one of which (Brave, added in v0.10.0) is a keyed official API that cannot be CAPTCHA'd. The parallel-multi-query row drops `parallel_search_web`, which shares the defect.

The added guidance states plainly that reordering, leading with a distinctive term, and phrase-quoting all fail, so query rewriting is not a workaround; and that the fault is neither quota nor auth, so a key rotation will not help — a distinction worth spelling out because the symptom returns HTTP 200 and reads like a normal thin result set. Jina's `read_url`, `parallel_read_url`, the key-less arXiv/SSRN/BibTeX tools, rerank and dedup use different endpoints, are unaffected, and remain the preferred choice for their jobs.

Docs only — PATCH. Applied to `main` and `local-inference` in parity.

## v0.10.0 (2026-08-03)

Adds **Brave Search as a fourth connector** — `src/connectors/brave.py`, RRF-fused alongside SearXNG, Tavily and LinkUp, configured by `RESEARCH_BRAVE_API_KEY`. Optional like the other keyed connectors: absent key means the connector reports unconfigured and drops out of fusion silently.

The motivation is structural rather than incremental coverage. Everything else in the general-web lane is either scraped or metered. SearXNG's engines scrape Google-adjacent providers from the instance's own IP, so under sustained automated load they get CAPTCHA'd and rate-limited — and they fail *silently*, returning HTTP 200 with degraded or off-topic results rather than an error (see the two troubleshooting rows added in v0.9.2). Measured on a live instance during this release cycle: `brave` "Suspended: too many requests", `duckduckgo` CAPTCHA after roughly six rapid queries, `startpage` CAPTCHA, leaving Bing to serve blocked-client fallback pages into the fusion. Brave's API is a keyed lane over Brave's own independent index, so it cannot be served a bot-block page at all; it is the one general-web source in the stack whose availability does not degrade with query volume.

Implementation mirrors the existing connectors: `BraveConnector(Connector)` with `search()`, `is_configured()`, and a `_probe_url()` pointing at the API root so `GET /api/v1/health/connectors` proves reachability without spending a billed query. No official Python SDK exists, so it speaks HTTP via `httpx` in the same shape as the SearXNG connector. Three details are load-bearing: `count` is clamped to Brave's documented maximum of 20 rather than forwarding whatever `top_k` a caller passes (Brave rejects higher values); a response carrying no `web` key — which is what Brave returns when it answers a query only with videos or news — is treated as zero results rather than an `AttributeError`, so it fuses as a quiet non-contributor; and blank optional parameters are omitted from the query string instead of being sent as empty strings. Source IDs use the `br_` prefix, and Brave's `description` field maps to the `Source.content` contract.

New `tests/test_brave_connector.py` (16 tests): live-response-shape mapping, `br_` ID prefixing and distinctness, rank-descending scores, the absent-`web` and null-`web` paths, count clamping at both ceiling and floor, the key travelling in `X-Subscription-Token` and never in the query string, blank-parameter omission, country forwarding, probe-URL-is-not-the-billed-path, no-network-when-unconfigured, and exception absorption so a failing connector degrades to zero sources instead of taking down the gather. Suite: 647 passed / 52 skipped (631 + 16 new), no regressions.

MINOR (0.9.x → 0.10.0): a new connector, three new `RESEARCH_BRAVE_*` settings, and a changed default connector set are additive public contract. No existing endpoint, citation shape, verifier gate, or cache key changes. Docs updated in parity: `.env.example`, `docker-compose.yml`, `docs/reference/configuration.md`, `SKILL.md`, the `search` tool docstring, and the env tables plus the connectors-are-parallel-not-failover anti-pattern in `CLAUDE.md` / `AGENTS.md` (kept byte-identical). Applied to `main` and `local-inference` in parity.

## v0.9.2 (2026-08-03)

Documentation fix — no code change. `docs/troubleshooting.md` still told operators that a missing engine is fixed by setting `disabled: false`, which stopped being true in v0.9.0: with `use_default_settings.engines.keep_only`, an engine absent from the allow-list does not exist, and SearXNG silently drops an unknown name there rather than warning. The row now states that both places must agree.

Adds two rows for the failure mode this release cycle was spent diagnosing, because neither is discoverable from a status code. A degraded SearXNG returns **HTTP 200 with no error field** whether its engines are CAPTCHA'd, rate-limited, or serving blocked-client fallback pages — so the first row points at `unresponsive_engines` (the only signal), notes that scraped engines trip at single-digit queries per minute, and points at `search.suspended_times` for how long a block lasts. The second covers the nastier variant: an engine that answers with confident but off-topic content (homepages, dictionary entries, unrelated forum threads), with the one-liner that tags each result by engine so the culprit is identifiable, and the reason deweighting does not help — RRF fuses on rank, so junk at any weight displaces good results.

Docs only — PATCH. Applied to `main` and `local-inference` in parity.

## v0.9.1 (2026-08-03)

Drops `google` and `reddit` from the SearXNG example config. Both were removed from SearXNG upstream between 2026.3.29 and 2026.8.1 — present in the former's engine registry, absent from the latter's — so naming them resolved to nothing. SearXNG does not error on an unknown name in `keep_only` or in an `engines:` block; it silently drops it, which is how a config rots without any signal. Found by diffing the shipped `keep_only` list against a live 2026.8.1 registry after deploying v0.9.0: 24 names in, 22 engines out. Google's removal is consistent with [discussion #5651](https://github.com/searxng/searxng/discussions/5651), where the maintainer could only get it responding through a Playwright service carrying a signed-in session cookie that expires within minutes.

Config-example only, no code change — PATCH. Applied to `main` and `local-inference` in parity.

## v0.9.0 (2026-08-03)

Rebuilds `companions/searxng/settings.yml.example` against upstream SearXNG 2026.8.1 and removes `bing` from the default `RESEARCH_SEARXNG_ENGINES`.

The example config had a structural bug that made it quietly not do what it looked like it did. It opened with a bare `use_default_settings: true` followed by a tiered `engines:` block — which reads as a curated set of ~14 engines, but upstream merges an `engines:` block into the ~250 stock engines **by name**, so every engine the file never mentions keeps its default state. On a live instance built from this template that worked out to 92 enabled engines, 79 of which the file never named. Most sat in categories a web query never touches, but five reached `general`, including `aol` — default-enabled, in the general pool, and returning HTTP errors. The file now uses `use_default_settings.engines.keep_only`, upstream's actual allow-list construct, so omission removes rather than silently permits. Documented at `docs.searxng.org/admin/settings/settings.html#use-default-settings`; the merge-by-name semantics are stated there explicitly.

Two engine entries asserted upstream states that had since changed. `google news` was disabled citing issue [#5852](https://github.com/searxng/searxng/issues/5852) with PR [#5984](https://github.com/searxng/searxng/pull/5984) as a blocked draft POC — that PR merged and the issue closed as completed on 2026-05-17, so the stated reason had been false for eleven weeks. `karmasearch` (plus its images/videos/news variants) was disabled "until a durable fix ships upstream"; there will not be one, because the engine was **deleted** from SearXNG in PR [#6213](https://github.com/searxng/searxng/pull/6213) on 2026-06-07 after Cloudflare 403s proved unbeatable from every tested IP including Tor exits ([#5976](https://github.com/searxng/searxng/issues/5976)). Four entries naming a removed engine are dead config, not disabled engines, and are gone.

`bing` is now disabled by default, and dropped from `RESEARCH_SEARXNG_ENGINES` in `src/config.py`, `.env.example`, `docker-compose.yml`, and the env tables in `CLAUDE.md` / `AGENTS.md` / `docs/reference/configuration.md`. Measured cause: asked for RAG evaluation benchmarks, Bing returned "Microsoft Official Home Page", "Sign in to your account", "Outlook" and "Microsoft 365"; asked something else it returned unrelated Chinese forum threads about CPU temperatures. That is Bing's blocked-client response, served at HTTP 200 with no error field. Because RRF fuses on rank, junk at any weight displaces good results, so deweighting is not a remedy — the entry stays in `keep_only` with a copy-pasteable test so operators whose egress Bing tolerates can re-enable it in one flag.

The engine set gains `semantic scholar`, `pubmed`, `openairepublications`, `mdn`, `askubuntu`, `superuser` and `pypi` — all key-less, all previously running unmanaged as defaults, all appropriate for a research backend — and `wikidata` moves from disabled to enabled. Two operational sections are new. **Health check**: a degraded SearXNG returns HTTP 200, never an error, so the `unresponsive_engines` field is the only signal that engines are CAPTCHA'd or suspended; the file shows the one-line query for it and the threshold worth alerting on. **Durable lanes**: scraped engines lose the anti-bot arms race structurally — upstream has now removed engines outright over it, and got Google working only through a Playwright service carrying a signed-in session cookie that, per the maintainer, "expires really quickly" ([discussion #5651](https://github.com/searxng/searxng/discussions/5651)) — so an official-API lane (Brave Search API; or `use_official_api` + `api_key` on qwant/mwmbl/core/tagesschau) is documented as the answer for sustained automated load.

`limiter` stays `false`, and now says why: it throttles traffic **inbound** to your instance, to stop other people's bots riding it and burning your server IP's reputation. For a private JSON-API backend the only client is your own connector, so enabling it would rate-limit exactly the traffic the instance exists to serve — pace on the caller side instead, and set it true the moment the instance is publicly reachable.

MINOR (0.8.x → 0.9.0): a changed default in `RESEARCH_SEARXNG_ENGINES` and a restructured recommended configuration are consumer-visible, matching the class used for v0.8.0. No Python source changed beyond that one default; the six MCP tools, the five STRUCTURAL verifier gates, the relevance gate, citation shapes, and cache keys are untouched. Applied to `main` and `local-inference` in parity.

## v0.8.1 (2026-08-03)

Fixes the URL `companions/jina-mcp`'s `search_ssrn` returns for SSRN records that carry no DOI. The tool preferred `doi` and fell straight through to the OpenAlex work ID, so a DOI-less record surfaced as `https://openalex.org/W3121731372` — a resolvable link, but an inconsistent one next to the `https://doi.org/10.2139/ssrn.*` rows beside it, and a detour for a reader who wants the paper. OpenAlex carries the real SSRN page on those records at `primary_location.landing_page_url`, so the fallback chain is now DOI → SSRN landing page → OpenAlex ID, with the work ID demoted to a genuine last resort. Live-verified on the query that surfaced it (`algorithmic trading market microstructure`): the previously-OpenAlex row now returns `https://autopapers.ssrn.com/sol3/papers.cfm?abstract_id=245795`, and zero OpenAlex fallbacks remain in the result set.

Output-shape change confined to one field of one tool, no API/config/contract change elsewhere — PATCH. Applied to `main` and `local-inference` in parity.

## v0.8.0 (2026-08-03)

Brings Jina in-repo as a bundled companion: [`companions/jina-mcp/`](companions/jina-mcp/), a single-file Python MCP server exposing 19 tools. The recommended `jina` config in every doc changes from `"type": "http"` against `https://mcp.jina.ai/v1` to stdio against the bundled server. Tool names are unchanged, so `mcp__jina__*` references in the bundled skill, `CLAUDE.md`, and any downstream routing keep resolving — no consumer edits required.

The hosted server had become unusable on exactly the tier this project recommends. Its entire search family POSTs to `svip.jina.ai` (`src/utils/search.ts:72,108,142,276` upstream), a paid lane that answers a trial-credit key with `HTTP 500 {"error":"Not enough credits"}`. Because the hosted worker returns `response.statusText` and discards the body, what reached callers was a bare `Internal Server Error` — a billing condition indistinguishable from an outage. From ~1 Aug 2026 this took out `search_web`, `parallel_search_web`, `search_arxiv`, `search_ssrn`, and `search_images` for every free-10M-tier user, while `read_url`, the rerank/embeddings tools, and `extract_pdf` kept working, which made the failure read as partial and intermittent rather than lane-shaped. Tracked upstream at [jina-ai/MCP#32](https://github.com/jina-ai/MCP/issues/32) and [jina-ai/reader#1258](https://github.com/jina-ai/reader/issues/1258), both open and unacknowledged at time of writing. Key rotation is not a remedy and is worth stating plainly: a replacement key is another trial key, and the lane refuses trial credits by design — verified across nine keys, two of which held millions of unspent trial tokens and were refused identically, while genuinely exhausted keys returned a *different* string (`run out of its token`). The two conditions are distinguishable, so the bundled server distinguishes them: `show_api_key` reports both balances, and every failure path names what the server actually said.

Three routing decisions differ from the hosted implementation. **Web search targets `s.jina.ai`**, which accepts trial credits; its validator rejects `num > 20` while the hosted server declares a default of 30, so the bundled server never sends `num` at all — it takes the default page and slices client-side, making the cap unreachable from the tool surface regardless of what a caller passes. **Academic search leaves Jina entirely.** The hosted server scoped arXiv and SSRN with a `domain:` body param that only `svip` interprets; `s.jina.ai` accepts the param and silently ignores it, returning general web results (confirmed by a control query returning byte-identical results with and without it) — so repointing alone would have produced plausible, wrong answers rather than an error. `search_arxiv` now uses the arXiv export API and `search_ssrn` uses OpenAlex filtered to the SSRN source, both free and key-less, with `search_bibtex` on DBLP → Semantic Scholar as the hosted server already did. This is a capability gain, not parity: `search_arxiv` accepts native arXiv field syntax the wrapper never exposed (`cat:cs.CL AND abs:"retrieval augmented"`, `au:Vaswani`) and a `sort="date"` mode for newest-first, which matters for literature review. **Every error surfaces the response body**, with lane-aware guidance attached — the discarded-body bug is the single reason the original outage took days to diagnose rather than minutes.

Two tools degrade deliberately rather than silently. `search_images` has no free-lane equivalent (`s.jina.ai` returns 503 for `type: "images"`), so it stays on `svip` and returns an explanatory error without paid balance; `search_jina_blog` needs an optional `JINA_GHOST_KEY` and says so when unset. Two are not carried over: `expand_query` (12k tokens/call, already flagged AVOID throughout the docs) and `deduplicate_images`. One upstream breakage is out of scope for any client: site-restricted search fails regardless, because `s.jina.ai` proxies both the `X-Site` header and the `site:` operator to the same degraded backend — the `site` argument is wired and documented as currently-broken rather than removed, so it starts working when Jina fixes it.

MINOR (0.7.x → 0.8.0): a new bundled component and a changed recommended configuration are additive-but-consumer-visible. The parent server's own contract is untouched — six MCP tools, the five STRUCTURAL verifier gates, the relevance gate, citation shapes, and cache keys are all unchanged, and no Python source under `src/` was modified. Docs updated in parity: `docs/guides/setup-companions.md` (full install section, table row, order list — a user following that guide previously never installed the companion at all), `companions/README.md` (Jina moves out of "Not bundled"), `docs/guides/triple-stack-setup.md` (Stack 4 config plus three new troubleshooting rows), `docs/reference/mcp-configs.md` (config block and corrected tool inventory), `README.md` (step 5 now installs before registering; the stack table marks Jina bundled), `docs/guides/free-tier-strategy.md` (corrects a claim that became false — the hosted free tier does not cover search, and arXiv/SSRN/BibTeX now cost nothing against the Jina allowance at all), `docs/concepts/fallback-chains.md` and `companions/gptr-mcp/README.md` (two further `site:`-scoped routes the first sweep missed), and `CLAUDE.md` / `AGENTS.md` (kept byte-identical). Verified against a live trial key: 19/19 tools respond, 17 fully functional and 2 returning their documented explanatory errors, over a real stdio MCP handshake.

## v0.7.1 (2026-08-01)

Dependency fix — pins `fastmcp>=3.3,<3.4` (was `>=0.1.0`). The stdio MCP server and the test suite both target FastMCP 3.x semantics — since v0.5.x the `@mcp.tool()` decorator is expected to leave the original coroutine bound at the module name, and the tool-wiring tests resolve tools by module attribute on that basis (`tests/test_cache.py` `_tool_fn`). Under the old floor-only pin, an environment resolving fastmcp 2.x (where the decorator replaces the module attribute with a non-callable `FunctionTool`) made a fresh install look broken: **19 tool-wiring test failures** (`'FunctionTool' object is not callable`) across `test_cache.py`, `test_codex_t5_citation_extraction.py`, and `test_codex_t8_v030_citation_unification.py` — the same fresh-clone-looks-broken class v0.6.4 fixed for the missing-key case. The upper bound is `<3.4` deliberately: fastmcp 3.4.x moves to starlette ≥1.x, which conflicts with `fastapi<0.119`'s `starlette<0.49` requirement, so a joint resolve either backtracks anyway or breaks the REST stack; 3.3.x is the verified line (3.3.1 is what the suite and server are exercised against). No code change; no public-contract change beyond the dependency constraint — PATCH. Keyless suite on a conforming environment: 631 passed / 52 skipped, zero failures. Identical on `main` and `local-inference`.

## v0.7.0 (2026-08-01)

Adds a **connector liveness surface**: `GET /api/v1/health/connectors`. Until now the server's only notion of connector health was config presence — `/health` lists `get_active_connectors()`, which filters on `is_configured()` (an env-var check), and a configured-but-dead backend was discovered only when a live query failed inside `SearchAggregator.search()` and was logged-and-dropped from fusion. The three states that matter — key/host present, endpoint actually answering, and neither — were indistinguishable from outside. The new endpoint really contacts each connector in parallel (`asyncio.gather` with per-connector isolation so one misbehaving probe cannot take down the report) and classifies each as `ok` / `unreachable` / `unconfigured` (plus `error` for a probe that itself failed), with per-probe latency on every configured probe — successes and failures alike. Each probe runs under a true **wall-clock deadline** (default 2s, via `asyncio.timeout`) — httpx's own timeout is per-phase inactivity, so without the outer deadline a slow-drip response could hold the unauthenticated request open far longer — and **redirects are not followed**: a 3xx already proves liveness. The doctor enforces the deadline independently as well (with a 1s grace), so even a connector whose `health()` override ignores `timeout_s` cannot stall the report — it becomes that connector's `error` row. SearXNG is probed at its documented `/healthz`; Tavily and LinkUp at their public API roots — for those two, `ok` proves **reachability, not credential validity** (validating a key would spend a billed call, so it is deliberately out of scope and stated in the schema docstring). Unconfigured connectors are still reported: surfacing all three states side by side is the point. Probe failure details carry the exception **type** only, never the message — httpx error messages embed the probed URL, and a SearXNG host may be an internal address.

Implementation: a `ConnectorHealth` dataclass plus a default `Connector.health()` (driven by a per-connector `_probe_url()`) in `src/connectors/base.py`, a new `src/connectors/doctor.py` (`check_connectors()`), `ConnectorHealthEntry`/`ConnectorHealthResponse` schemas, and the route. `status` is a typed `Literal["ok", "unreachable", "unconfigured", "error"]` shared between the dataclass and the OpenAPI schema, so the finite state set is part of the published contract. The existing `/health` endpoint is byte-identical and still performs zero network I/O — a regression test pins its exact legacy shape. New `tests/test_connector_health.py` (20 tests: the full three-state report side by side, a hanging `health()` override that cannot stall the gather, any-HTTP-status-is-alive, redirect-not-followed (a 3xx is `ok`), timeout/connect-error classification, the wall-clock deadline cutting a slow drip, failure latency, parallel-not-serial execution, no-network guarantees for the unconfigured and no-probe paths, the URL-never-in-detail output-boundary regression, doctor isolation with an exploding connector, probe-URL contracts for all three connectors, endpoint schema, and the `/health` exact-legacy-shape no-network regression).

This is a MINOR (0.6.x → 0.7.0): a new public REST endpoint and two new response schemas are additive public contract. No existing endpoint, citation shape, verifier semantics, cache key, or output changes; the five STRUCTURAL verifier gates, the relevance gate, and the MCP tool surface (six tools) are untouched — the doctor is deliberately REST-only. Applied to `main` and `local-inference` in parity; the connector layer is identical on both branches.

## v0.6.5 (2026-07-31)

Documentation addition — no code change. The bundled `skills/research-workflow/SKILL.md` gains a **dead-repo recovery** procedure covering a failure mode the skill previously had no answer for: the search succeeded but the *result* is dead. Search indexes serve deleted, renamed, transferred and private repositories — a GitHub index was observed returning entries that 404 within hours of being surfaced — so a `404` on clone means the index is stale, not that the project is gone. Three coordinated additions: the **Repository Discovery** fallback chain gains a branch distinguishing a failed *search* from a dead *result*, with the recovery ladder inline; new **Pattern 17** documents the full chain with runnable commands (owner-account probe → same-account sweep → name search → exact-description search), identity verification (README match plus `git log --reverse` history predating the disappearance), metadata **re-baselining** from the clone rather than the index snapshot, and a four-way outcome taxonomy (RECOVERED / REPLACED / DEAD / PRIVATE) so a later pass neither re-surveys settled ground nor loses the gap; and new **Anti-Pattern 7** carries six wrong/right pairs at the point of failure.

Two findings drive the specifics. The **exact-description search is the discriminator, not the name** — generic repository names collide heavily (one dead repo returned 37 same-name hits, none of them the project, while its description phrase returned exactly one, under a different owner). And a **404 on the owner account itself** means the account was renamed or transferred, so the project is most likely alive under a new owner with the same repository name — a case the name search alone resolves only by accident. Re-baselining matters because index snapshots drift badly: one recovered project was indexed as "0 stars, new" and was in fact 191 commits with 64 stars, pushed the same day, which moved it across candidate tiers. Field result across one discovery pass: four dead candidates → two fully recovered (both top-tier), one functionally replaced, one genuinely gone.

No public-contract change — no API schema, citation shape, verifier semantics, cache key, or output change; no routing or tool-selection change; the five STRUCTURAL verifier gates and the relevance gate are untouched — so this is a PATCH. The skill's own frontmatter `version` stays at 1.0.0 per existing convention (it has been stable across v0.5.2, v0.6.0 and v0.6.2, which all edited this file). Applied to `main`; **`local-inference` still needs the same patch to restore the documented byte-identity of the bundled skill across branches.**

## v0.6.4 (2026-07-19)

Fixes a first-run failure that made a fresh clone look broken: with no `RESEARCH_LLM_API_KEY` set, `pytest` reported **19 failures**. The cause was not the tests — the OpenAI SDK raises `OpenAIError: Missing credentials` at client **construction** on an empty key, and `OpenRouterClient.__init__` builds its `AsyncOpenAI` eagerly, so every object owning a client became un-constructible. Pure unit tests were the visible casualty: `tests/test_synthesis.py::TestSynthesisEngine::test_init_defaults` is marked `@pytest.mark.unit`, takes no fixture, and does nothing but `SynthesisEngine()` before asserting two float attributes — it raised on the first line. The same root cause took down request-validation and tool-signature tests in `test_api.py`, `test_cache.py`, `test_codex_t8_v030_citation_unification.py`, `test_e2e.py`, `test_enhanced_endpoints.py`, and `test_synthesis.py`. Construction was never the intended guard: `settings.require_llm_key()` already fail-fasts at the MCP and REST entrypoints (`run_mcp.py` calls it on import), which is where a missing key should surface. `src/llm_client.py` now passes a `"not-configured"` placeholder when no key is set, so the client constructs and a real request fails with a normal upstream 401 instead of an import-time crash.

Note that setting a dummy key was **not** an equivalent workaround: it satisfies the `live_llm` fixture guard in `tests/conftest.py`, which un-skips 31 live-LLM tests that then fail against the fake credential (18 failed / 624 passed / 21 skipped). The placeholder here is internal to the client and leaves `RESEARCH_LLM_API_KEY` unset, so those tests keep skipping correctly. Keyless suite goes from **19 failed / 590 passed / 52 skipped** to **611 passed / 52 skipped**, with the skip count unchanged and every previously-passing test still passing (590 + 19 + 2 new = 611).

No public-contract change — no API schema, citation shape, verifier semantics, cache key, or output change; the only observable difference is that a misconfigured deployment now surfaces its missing key at the entrypoint guard or as an upstream 401 rather than as a construction-time exception — so this is a PATCH. Also adds two integration tests (`tests/test_gate_fail_open.py`) covering REST fail-open on `/synthesize/enhanced` and `/synthesize/p1`: both endpoints already routed a PARTIAL-with-zero-good gate decision through `apply_fail_open()` so synthesis proceeds over set-aside sources with a low-relevance caveat instead of refusing, but that behavior shipped untested end-to-end. Identical on `main` and `local-inference`.

## v0.6.3 (2026-07-05)

Adds a source-**evidence discipline** to the synthesis prompt surface: rank sources by authority (primary/authoritative sources — official docs, filings, changelogs, peer-reviewed papers, standards — carry factual claims, while forum/social/community sources are treated as community-sentiment evidence, weak for a factual claim unless corroborated); separate established fact from source-backed inference from unresolved uncertainty; and flag single-source or disagreeing claims instead of implying consensus. The discipline lives in ONE shared `EVIDENCE_DISCIPLINE` constant in `src/synthesis/citations.py` (mirroring how `CITATION_FORMAT_GUIDE` is shared) and is injected across all three synthesis prompt families, because `synthesize` and `reason` do **not** use `RESEARCH_SYSTEM_PROMPT` — they route through the aggregator style prompts and the outline SECTION/CRITIQUE/REFINE pipeline. So the fragment lands in `RESEARCH_SYSTEM_PROMPT` (the `research` tool), the aggregator COMPREHENSIVE/COMPARATIVE/ACADEMIC/REASONING prompts (`synthesize` non-outline presets + `reason`), and the outline SECTION/REFINE prompts (`synthesize` comprehensive/academic/tutorial presets), with matching checks added to the outline CRITIQUE prompt; the CONCISE style (the `fast` preset) gets a compressed one-line form (`EVIDENCE_DISCIPLINE_BRIEF`) so it stays terse. `OUTLINE_PROMPT` (headings only) is untouched. In `RESEARCH_SYSTEM_PROMPT` the now-subsumed "Note when information is limited or uncertain." line is removed and the recency line reworded ("Prefer recent authoritative sources when timeliness matters."), since authority now belongs to the fragment and recency does not.

No public-contract change — no API schema, citation shape, or verifier `passed` / `soft_warnings` semantics change; the five STRUCTURAL verifier gates and the relevance gate are untouched — so this is a PATCH. `SYNTH_CACHE_VERSION` is bumped (5 → 6) because the new prompt changes synthesis prose for the same inputs, so pre-v6 cached syntheses are not served. Adds `tests/test_evidence_discipline.py` (twelve tests: presence across every final prose surface, absence from `OUTLINE_PROMPT` and the CONCISE full-block negative controls, brace-safety `.format()` regression, and the cache bump); the existing citation-guide-needle regression (`test_codex_t7_v022_fixes.py`) passes unchanged. Cleared by codex GPT-5.5 high adversarial DESIGN review (session `019f32a9`) across design and fix turns to verbatim "Zero remaining findings"; the unit suite passes with no new failures on the existing baseline (the deselected real-API integration tests need a live LLM key). The `EVIDENCE_DISCIPLINE` constant and all injected prompts are byte-identical on `main` and `local-inference`.

## v0.6.2 (2026-07-05)

Documentation addition — no code change. The bundled `skills/research-workflow/SKILL.md` gains a **"Framing a deep-research query (EXPLORATORY / SYNTHESIS)"** section covering the caller-side discipline the skill previously left implicit: how to shape the query string handed to `discover` / `synthesize` before classification. It states that the engine has no conversation memory — it acts only on the query text and the sources passed to it — and gives five rules: lead with the goal and the decision it informs; embed all context (names, dates, versions, ruled-out options) in the query string; declare the source hierarchy when epistemics matter (primary/authoritative sources carry claims, forum/social results are weak signal only, never sole support for a fact); name include/avoid constraints; one mission per query. It notes that the engine already decomposes into typed sub-aspects, detects gaps, and surfaces contradictions, so a well-framed query is what makes those stages fire on the right axes. No routing, tool, or verdict-handling change; the five STRUCTURAL verifier gates and the relevance gate are untouched. Identical on `main` and `local-inference` (the bundled skill is byte-identical across branches).

## v0.6.1 (2026-06-25)

Documentation alignment for the v0.6.0 gate fail-open change — no code change. Three overview docs still carried the pre-fail-open absolute framing: the README quality-gate feature bullet said the gate "keeps low-quality sources out of synthesis"; `docs/concepts/architecture.md` said scoring "rejects sources below a quality threshold before they enter the LLM context"; and `docs/concepts/presets.md` described a sub-threshold average as one that "rejects the whole set". All three now note that a REJECT **fails open** over the set-aside sources with a low-relevance caveat — when any source clears `RESEARCH_FAIL_OPEN_MIN_SOURCE_SCORE` (default 0.3) — instead of refusing. The primary v0.6.0 behavior docs (`docs/reference/mcp-tools.md`, the bundled `skills/research-workflow/SKILL.md`, `CLAUDE.md`/`AGENTS.md`, `.env.example`, `docs/reference/configuration.md`) were already correct; `docs/reference/rest-api.md` and `docs/troubleshooting.md` describe the post-synthesis output verifier (unchanged) and are untouched. Identical on `main` and `local-inference`.

## v0.6.0 (2026-06-25)

Generalizes the v0.5.0 entity-coverage demotion to the **pre-synthesis relevance gate**: a content gate scores and labels, it never silently deletes or refuses. Previously a REJECT decision (average source relevance below `reject_threshold`) or the PARTIAL-with-zero-good edge case returned a `## Source quality insufficient` block and never invoked the synthesizer — so a query whose corpus held weak-but-usable sources got a flat refusal instead of a best-effort answer. The gate now **fails open**: when at least one source clears a fail-open floor (`RESEARCH_FAIL_OPEN_MIN_SOURCE_SCORE`, default 0.3 = the REJECT threshold), `synthesize` runs over the set-aside (rejected) sources, prepends a low-relevance caveat to the answer, and marks the result non-cacheable. Only when *no* source clears the floor — no positive evidence to ground an answer — does the gate still hard-refuse with the `## Source quality insufficient` block. Four companion demotions ride along: MINOR contradictions stay internal diagnostics (only MODERATE/MAJOR reach the synthesis prompt, via a canonical `surfaced` view); the contradiction detector's per-source input budget binds (a large source set no longer overruns it, and a starved budget suppresses source content rather than overflowing); rejected sources keep their provenance (identity, score, reason) in the gate result instead of vanishing; and a contradiction-detector error soft-warns rather than hard-failing the synthesis.

**Public contract change.** REJECT and PARTIAL-with-zero-good above the floor now return a caveated synthesis instead of refusing; fail-open syntheses are explicitly non-cacheable (the flag is set on the result, never inferred from the caveat's presence, so the v0.5.0 entity-coverage soft-pass stays cacheable and the two demotions compose); the quality-gate schema gains a `rejected_sources` array; and `SYNTH_CACHE_VERSION` is bumped (4 → 5) so results produced under the old refuse-by-default behavior are not served. A passing synthesis can now open with a `low source relevance (fail-open)` caveat — clients should treat such a result as weakly grounded, not authoritative. The new `RESEARCH_FAIL_OPEN_MIN_SOURCE_SCORE` knob (default 0.3) sets the floor: raise it to refuse more aggressively, lower it to fail open over weaker corpora. The five STRUCTURAL verifier hard gates (empty / reasoning-only / truncated-at-ceiling / failed subcall / zero citations when sources were provided) and the safety gate are unchanged. The agent-instruction block in `CLAUDE.md` / `AGENTS.md`, the bundled `skills/research-workflow/SKILL.md` verdict-handling, and `docs/reference/mcp-tools.md` are updated accordingly. Cleared by codex GPT-5.5 high adversarial review (session `019ef81c`) across design, implementation, and backport turns to verbatim "Zero remaining findings — ship as is."; the suite passes with no new failures on the existing baseline (the pristine-vs-port FAILED set is identical on both `main` and `local-inference`, with thirteen new gate-demotion tests added). Identical gate behavior on `main` and `local-inference`; each branch keeps its own backend default.

## v0.5.2 (2026-06-24)

Documentation alignment — no code change. The bundled `skills/research-workflow/SKILL.md` still taught the pre-v0.5.0 behavior: its "Verifier Verdict Handling" section listed a discussed query entity absent from every retained source as a hard-gate condition (prepending `# Synthesis verification FAILED`) and told agents to retry or re-frame on it. That contradicted the same repo's `CLAUDE.md` / `AGENTS.md` instruction block and `docs/reference/`, both already on the v0.5.0 advisory contract — so an agent following the bundled skill would retry or fall back on a synthesis the engine now passes. The skill's verdict-handling section now matches: entity-coverage is removed from the structural hard-gate list and from the failure-diagnosis bullets, and the soft-warning note documents the graduated advisory caveats (`treat as UNVERIFIED` / "frames the gap" / `surface-form variant` / `emphasis/framing`), that the synthesis still PASSES, that a passed result (or cache hit) no longer implies clean entity-coverage, and that soft warnings are not retried. The five STRUCTURAL hard gates are unchanged. Identical on `main` and `local-inference` (the bundled skill is byte-identical across branches).

## v0.5.1 (2026-06-24)

Documentation alignment for the v0.4.2 / v0.5.0 changes — no code change. `docs/reference/mcp-tools.md` still listed "any discussed entity absent from every retained source" as a hard-failure condition and described the entity-coverage check as hard-failing; both now reflect the v0.5.0 demotion (advisory soft caveat, graduated `treat as UNVERIFIED` / `surface-form variant` / `emphasis/framing`, and the note that a passed result no longer implies clean entity-coverage). `docs/reference/rest-api.md` gains the same soft-condition note. The new `RESEARCH_RCS_CONCURRENCY` knob (v0.4.2) is now documented in `docs/reference/configuration.md` and `.env.example`. `docs/troubleshooting.md` already listed only the structural hard-fail conditions and is unchanged.

## v0.5.0 (2026-06-24)

Demotes the post-synthesis entity-coverage check from a hard gate to an advisory soft warning. A synthesis that discusses a query entity absent from every retained source previously hard-failed (`# Synthesis verification FAILED`, result not cached); it now PASSES with a `*Verification notes:*` caveat folded into the returned text. This removes four documented false-positive classes — ALL-CAPS query framing ("MEASUREMENT PLANE"), lexical surface variants (a source saying "dockerd" for "Docker Engine", "wsl2" for "WSL"), version-suffix forms, and legitimately-absent specific entities — that were destroying correct, well-cited syntheses. The split now only graduates caveat strength: cited-adjacent uncovered entities get a "treat as UNVERIFIED" note, surface variants get a "surface-form variant" note, and framing gets an "emphasis/framing" note. The five STRUCTURAL gates (empty / reasoning-only / truncated-at-ceiling / failed subcall / zero citations when sources were provided) remain HARD.

**Public contract change.** Because `cache_eligible = verdict.passed`, demoted outputs now pass, are cached, and are returned with their `UNVERIFIED` caveat at every cache site (including `/reason`, whose entity set is back-filled by `finalize_synthesis`). So `passed=True` (or a cache hit) no longer implies entity-coverage is clean — clients must inspect `soft_warnings` / the `*Verification notes:*` line for grounding caveats. The agent-instruction block in `CLAUDE.md` / `AGENTS.md` is updated accordingly. Adds surface-variant and uppercase-framing verifier test suites and flips ten existing entity-coverage assertions from hard-fail to soft. Cleared by codex GPT-5.5 high adversarial review (session `019ef81c`, three turns to "Zero remaining findings"); the verifier and entity-extraction suites pass with no new failures on the existing baseline.

## v0.4.2 (2026-06-24)

Sizes the quality-gate relevance scorer and the RCS contextual-summarizer with the same reasoning-aware budget the synthesis and contradiction stages already use (`derive_effective_budget`), and runs the per-source RCS summaries with bounded concurrency. On a reasoning model (the default `Qwen3-30B-A3B-Thinking`), the old flat scorer budget (500 plus a separate 1536 headroom) and the flat 400-token RCS budget were consumed by chain-of-thought before the scores/summary landed in `content`, silently degrading the gate to its keyword-heuristic fallback and dropping contextual summaries; both now share the model's reasoning headroom (scorer budget 2036 → 8692 on the default model). The serial per-source summarize loop becomes a bounded `asyncio.Semaphore` (new `RESEARCH_RCS_CONCURRENCY`, default 4) that preserves source order and propagates errors unwrapped, removing the N×latency cost that timed out the comprehensive preset over many sources. `RESEARCH_LLM_SCORING_HEADROOM` is now a no-op (retained for compatibility). The synthesis cache version is bumped (3 → 4) so results produced under the old starved budgets are not served. Adds RCS budget and concurrency unit tests and updates the scorer-budget test. No API or pipeline-contract change. Cleared by codex GPT-5.5 high adversarial review (session `019ef81c`); the suite passes with no new failures on the existing baseline.

## v0.4.1 (2026-06-24)

Fixes a live `TypeError` on the `reason` MCP tool and the `/reason` REST route. The synthesis wrapper passed a `style` argument that `SynthesisAggregator.synthesize_with_reasoning` did not accept, so any sources-bearing reasoning call (every REST `/reason`, and `reason` in sources-aware mode) raised `synthesize_with_reasoning() got an unexpected keyword argument 'style'`. The signature now accepts `style` (default `comprehensive`) and threads it to the returned `style_used`; the fixed chain-of-thought prompt is unchanged, so `style` only labels the response. The whole suite had masked the crash by mocking the method — a non-mocked regression test now exercises the real signature. No configuration or pipeline-contract change. Cleared by codex GPT-5.5 high adversarial review (session `019ef81c`); the suite passes with no new failures on the existing baseline.

## v0.4.0 (2026-06-19)

Replaces Ref with [Context7](https://context7.com) as the Triple Stack's documentation-lookup MCP. The bundled `research-workflow` skill, the pasteable agent-instruction block in `CLAUDE.md` / `AGENTS.md`, and every setup and reference doc now route library and API documentation queries to Context7. The Triple Stack keeps its name and three-tool shape — it is now Context7 + Exa + Jina. No change to this server's API, configuration, or synthesis pipeline; the only source edits are docstrings, and the unit suite shows no new failures against the existing baseline.

### Context7 as the documentation tool

Context7 is a two-step lookup: `resolve-library-id` maps a library name to a Context7 ID, then `query-docs` returns up-to-date, version-aware documentation. Every routing reference that previously called `ref_search_documentation` now resolves the library and queries its docs. The companion registration changes from Ref's hosted HTTP endpoint to Context7's stdio form (`npx @upstash/context7-mcp`); the updated block is in `docs/reference/mcp-configs.md` and `docs/guides/triple-stack-setup.md`.

### Ref's URL-reading role is retired, not reassigned

Ref also exposed `ref_read_url` for fetching a documentation URL as markdown. Context7 looks up docs by library name, not by reading an arbitrary URL, so it cannot fill that slot — and rather than substitute a weaker tool, the URL-reading fallback chains drop the step. Documentation URLs now read through Jina's free reader (then Brightdata), like any other URL.

Ref stays a drop-in alternative if you prefer it: the docs note that switching the documentation MCP back is a matter of editing the routing references in `skills/research-workflow/SKILL.md` and `CLAUDE.md`.

## v0.3.9 (2026-06-06)

Fixes a residual of the v0.3.8 entity-coverage false-positive: descriptive query vocabulary was still over-extracted as groundable entities, so a correct, well-cited synthesis whose query carried an evaluative adjective ("Optimal hosting...") or an acronym-prefixed compound ("AI-served sites") could still hard-fail the coverage check. Extraction-only change — no API, configuration, or pipeline-contract change, and the post-synthesis verdict logic is untouched. Cleared by codex GPT-5.5 high adversarial review (session `019e721b`) across design, implementation, and port turns with verbatim "Zero remaining findings — ship as is."; the entity-extraction precision suite passes and this change introduces no new unit-test failures on either `main` or `local-inference` (the full-suite baseline is unchanged).

### Descriptive query vocabulary precision

The v0.3.8 citation-adjacency split decides a discussed-but-uncovered query entity by whether it carries an in-sentence `[N]` citation, which separates a fabricated source attribution from coined-label framing. A common descriptive word breaks that signal: an evaluative adjective like "optimal" pervades a synthesis about optimal hosting and lands next to a citation by sheer frequency, so the split misreads it as a fabricated attribution and hard-fails. The fix is upstream, in query-entity extraction, where these words should never have become candidate entities in the first place:

- Evaluative and superlative adjectives ("Optimal", "Best", "Fastest", "Cheapest", "Scalable", ...) are dropped, but only as standalone single-word candidates. A multi-word entity that merely opens with one ("Scalable Capital", "Optimal Dynamics", "Best Buy") is preserved whole.
- Acronym-prefixed descriptive compounds ("AI-served", "ML-based", "LLM-driven", "API-first") are dropped via a curated descriptive-tail set. Real hyphenated identifiers whose tail is a proper noun or ecosystem name ("AR-Foundation", "gRPC-Web", "AI-SDK"), or which carry a digit ("AI-2027") or a non-acronym prefix ("Web-LLM"), are preserved.

The verdict logic is unchanged: any entity that is still extracted remains fully hard-fail eligible. Surface-form / alias normalization (a real entity that sources name only by a paraphrase) is a separate, harder problem and is explicitly out of scope.

## v0.3.8 (2026-06-05)

Fixes a false-positive in the post-synthesis entity-coverage verifier: queries framed around coined or internal labels (a project codename, a decision-option label, or a real name the search missed) were hard-failing otherwise-sound syntheses. No API, configuration, or pipeline-contract change. Cleared by codex GPT-5.5 high adversarial review across design, implementation, and port turns; the unit suite passes on both `main` and `local-inference`.

### Entity-coverage citation adjacency

The entity-coverage check only ever inspects entities drawn from the query, so a discussed-but-uncovered entity is one of two things: a fabricated source attribution (the synthesis binds a `[N]` citation to an entity no retained source covers) or query-framing vocabulary the corpus cannot contain. Only the first is treated as a hard failure. An uncovered entity that appears without an in-sentence citation now downgrades to a soft warning instead of hard-failing the whole synthesis. Gap-framing ("no source for X") is classified per entity, so an entity the synthesis explicitly frames as a gap stays a soft warning even when a different uncovered entity is not framed.

The trade is deliberate: an uncited factual claim about an uncovered entity is soft-flagged rather than blocked, because no offline signal separates it from legitimate framing vocabulary. A citation bound to an uncovered entity still hard-fails, so the fabricated-source-attribution case the verifier was built to catch is preserved.

## v0.3.7 (2026-05-29)

Fixes a cosmetic leak in `synthesize` output and restores FastMCP 3.3.1 test compatibility. The synthesis fix is a behavior change in the free-form synthesis path only — no API, configuration, or pipeline-contract change. Cleared by codex GPT-5.5 high review session `019e721b` ("Zero remaining findings — ship as is.") after nine review turns; the full unit suite passes on both `main` and `local-inference`.

### Synthesis output discipline

The thinking-mode default model (Qwen3-30B-A3B-Thinking) sometimes appended a self-narrated changelog ("Key Corrections Implemented: ...") to its free-form synthesis, and the aggregator returned it verbatim. The four free-form synthesis prompts (`comprehensive` / `concise` / `comparative` / `academic`) and the engine's `RESEARCH_SYSTEM_PROMPT` now instruct the model to wrap its entire answer in `<answer>...</answer>` and to put nothing after the closing tag. A new extractor (`src/synthesis/output_cleanup.py::extract_delimited_answer`) returns the wrapped content and drops anything after `</answer>`, where the changelog lands.

The extractor acts only on the delimiter boundary, never on content semantics, so a legitimate errata or "corrections made" section *inside* the answer is preserved. This delimiter approach was chosen after a nine-turn adversarial review proved that no content heuristic can reliably separate the model's self-changelog from a legitimate correction-notice section. The fallback is non-destructive: when the tags are absent, the full text is returned unchanged. The reasoning path (`synthesize_with_reasoning`) was already immune via its `<synthesis>` tags.

### FastMCP 3.3.1 test compatibility

The MCP tool-registry tests reached into FastMCP's private `_tool_manager._tools`, which FastMCP 3.3.1 removed. They now resolve each tool's coroutine by module attribute (`getattr(mcp_server, name)` — the `@mcp.tool()` decorator leaves the original function bound at the module name) and enumerate registered tools via the public `await mcp.list_tools()`. Test-only change; no runtime behavior is affected.

## v0.3.6 (2026-05-29)

Migrates the default synthesis model off `alibaba/tongyi-deepresearch-30b-a3b` (HuggingFace `Alibaba-NLP/Tongyi-DeepResearch-30B-A3B`), which was delisted from OpenRouter — its provider endpoint now returns HTTP 404 `No endpoints found`, breaking every hosted call. The replacement is **Qwen3-30B-A3B-Thinking-2507** (`qwen/qwen3-30b-a3b-thinking-2507` on OpenRouter, `Qwen/Qwen3-30B-A3B-Thinking-2507` on HuggingFace). This is a default-and-documentation change only — no pipeline logic, API surface, or configuration contract changed. Cleared by a fresh codex GPT-5.5 high review session (`019e721b`) with verbatim "Zero remaining findings — ship as is."

### Why this model

Qwen3-30B-A3B-Thinking-2507 is a near-exact structural match for the model it replaces: a 30B-A3B mixture-of-experts model (~3B active parameters, so the same cheap-to-serve profile), 131072-token context as served on OpenRouter (262K native on HuggingFace), reasoning-tuned, and thinking-mode-only — it emits chain-of-thought to the `reasoning` / `reasoning_content` field that the pipeline's extraction layer (`src/llm_utils.py`) already reads. Its OpenRouter slug contains `thinking`, which the existing reasoning-model detector (`is_reasoning_model`) already matches, so the chain-of-thought output-token headroom (`llm_reasoning_headroom` for synthesis, `llm_scoring_headroom` for the quality-gate scorer) applies with no code change. The synthesis pipeline remains model-agnostic — any OpenAI-compatible chat-completions model still works; this only changes the recommended default.

### What changed

- **Default model.** `src/config.py` `llm_model` default → the new model (OpenRouter slug on `main`, HuggingFace path on `local-inference`). `.env.example` and `docker-compose.yml` updated to match.
- **Context-window map.** `src/llm_utils.py` `MODEL_CONTEXT_WINDOWS` maps both id spellings to 131072 (the OpenRouter-served window; conservative for local HuggingFace deployments that can run the 262K native context). Unknown models still fall back to 32768, so the budget-aware source formatter never over-bounds.
- **Reasoning-model detection unchanged.** `_REASONING_MODEL_MARKERS` already contains `thinking`; no change was needed for the new model to receive chain-of-thought budget headroom.
- **Documentation.** README, CLAUDE.md / AGENTS.md (kept byte-identical), CONTRIBUTING, SKILL, and the `docs/` guides now reference the new model. GGUF quant guidance was genericized: specific community quanter repositories were replaced with a HuggingFace quant-search link and a `<quanter>` placeholder, because Qwen3 GGUF repos were not independently verified at release time. Quantization sizes and VRAM figures (≈18.7 GB Q4_K_M on a 24 GB GPU) are unchanged — they are determined by the 30B-A3B architecture, which is identical between the old and new model.
- **Packaging.** `pyproject.toml` description made model-agnostic (it no longer names a specific model, to avoid another migration the next time a hosted model is delisted); the `tongyi-deepresearch` keyword became `qwen3`.

### What did not change

The six MCP tool names and surface contracts, the REST endpoint shapes, the `[N]` citation contract, the preset thresholds, the `RESEARCH_*` environment variables, the synthesis / quality-gate / contradiction-detection / outline / RCS behavior, the verdict envelope, and the cache key fingerprint. The Phase 0 synthesis chokepoint shipped in v0.3.5 is untouched. This release changes which model the pipeline talks to by default and the docs that name it — nothing else.

---

## v0.3.5 (2026-05-25)

Centralizes every synthesis-result code path through a single post-synthesis chokepoint and fixes three real call-site deficiencies the prior architecture left in place. Locked by a codex GPT-5.5 high DESIGN session (`019e5b0f`, 6 turns) and cleared by the same continuous-review session across IMPL (3 turns), both with verbatim "Zero remaining findings — ship as is." per the ONE_SESSION rule (codex was reviewer-only throughout — Claude authored DESIGN and IMPL, codex critiqued both against the locked specification). The DESIGN draws on two May 2026 Peking University papers — LIFE-HARNESS (arXiv:2605.22166) on runtime-harness adaptation for deterministic LLM agents, and DeepWebBench (arXiv:2605.21482) on deep-research evaluation finding derivation and calibration carry ~70% of failure mass while retrieval is only ~12-14% — and treats Phase 0 as the substrate every later phase (1 through 7) builds on.

This is a backward-compatible release. No public signature, configuration, citation contract, or env-var change: the MCP tool surface and REST endpoint shapes are byte-stable; the `SynthesisVerdict` / `SynthesisVerdictSchema` envelope is extended with new fields that all default to empty/None so existing clients reading only `passed` / `hard_failures` / `soft_warnings` observe no change. The release lifts an architectural invariant on the synthesis call graph and closes a hallucination-detection silent-no-op on three call sites; the user-visible behavior change is that those three previously-quiet surfaces now run the full post-synthesis verifier with entity-coverage threaded through.

### The bugs

Three of the ten synthesis call sites had real deficiencies hidden by the pre-Phase-0 hand-rolled verification pattern:

1. **REST `/research` (preset path)** went directly from `aggregator.synthesize(...)` to `ResearchResponse(...)` with **no `verify_synthesis_output()` call between them**. Every other synthesis surface ran the verifier; this one shipped its content untouched. A preset-driven research call that hallucinated entities absent from every retained source was returned as the canonical answer with no failure header, no soft warning, no cache-eligibility check.
2. **REST `/research` (no-preset path)** called the verifier but passed `query_entities=None` and `sources_text=None`. The entity-coverage check inside `verify_synthesis_output` only fires when both are non-None, so the strongest hallucination-catch the v0.3.x line introduced was silently no-op on this surface.
3. **MCP `research`** had the same shape as the REST no-preset path — verifier invoked, both entity-coverage arguments passed as None, check silently bypassed.

Pre-Phase-0 the verification logic was duplicated at every call site (~30-50 lines per surface across REST `/synthesize`, `/reason`, `/synthesize/enhanced`, `/synthesize/p1`, MCP `synthesize` preset+no-preset, MCP `reason` sources-mode, plus the three real-debt sites above). Each surface independently constructed `query_entities`, `sources_text`, called `verify_synthesis_output(...)`, decided whether to `annotate_with_verdict(...)`, decided whether to cache. The duplication invited drift: every new surface had to remember the full pattern, and the three call sites above demonstrably forgot pieces of it.

### What changed

**A `FinalizedSynthesis` chokepoint normalizes every synthesis result through a single pure post-result function.** `src/synthesis/finalization.py` introduces `finalize_synthesis(*, query, result, sources, contradiction_result=None, query_entities=None, surface)` — the one function that takes a `dict` (`SynthesisEngine.synthesize` / `.research` return shape), an `AggregatedSynthesis` (`SynthesisAggregator.synthesize` / `.synthesize_with_reasoning`), or an `OutlinedSynthesis` (`OutlineGuidedSynthesizer.synthesize`), normalizes the three shapes into one common view, computes `query_entities` if not pre-provided, composes `sources_text` from the post-gate source set, calls `verify_synthesis_output(...)`, produces a `safe_content` (raw content if the verdict passed without soft warnings, otherwise `annotate_with_verdict` output), and returns a `FinalizedSynthesis` carrying `raw_content`, `safe_content`, `citations`, `source_attribution`, `confidence`, `style_used`, `llm_output`, the verdict, a `cache_eligible` flag (strict `verdict.passed` mirror), the surface tag, and any surface-specific `extras` (outline sections / sections dict / critique payload / engine `model` / engine `usage`). The function imports nothing from `engine.py`, `aggregator.py`, or `outline.py` beyond the result-type dataclasses — it cannot call a core synthesis method.

**Five surface wrappers are the only allowed callers of the three core synthesis classes.** `src/synthesis/wrappers.py` exposes `run_engine_synthesize`, `run_engine_research`, `run_aggregator_synthesize`, `run_aggregator_synthesize_with_reasoning`, and `run_outline_synthesize`. Each wrapper constructs the class instance internally (so callers do not import the class names), invokes its single method, and pipes the result through `finalize_synthesis(...)`. Engine wrappers raise a new `SynthesisInvocationError` when the engine returned an `{"error": ...}` dict — a true LLM-invocation failure distinct from a verifier hard-fail — so callers can surface that as HTTP 500 or an MCP error-line without the verifier seeing exception-message content as a synthesis attempt.

**An AST CI gate enforces the chokepoint.** `scripts/audit_synthesis_callers.py` walks `src/` and flags any non-allowlisted file that imports `SynthesisEngine`, `SynthesisAggregator`, or `OutlineGuidedSynthesizer` by static name (catches simple, aliased, submodule-pathed, and parenthesized-multiline `from ... import` forms), any `import src.synthesis.<core_module>` form, any `from src.synthesis import {aggregator|engine|outline}` submodule-name alias, any `<expr>.SynthesisAggregator|SynthesisEngine|OutlineGuidedSynthesizer` attribute access, any `<mapping>["SynthesisAggregator"|...]` subscript access, and the dynamic-lookup escape hatches (`getattr(_, "CoreClass")`, `globals()["CoreClass"]`, `eval("CoreClass")`, `importlib.import_module("...synthesis.aggregator")`, `__import__("src.synthesis.aggregator", fromlist=[...])`). The allowlist is the three core modules, the synthesis package `__init__.py`, and `wrappers.py`. `finalization.py` is intentionally NOT allowlisted: the gate must continue to enforce its "no core-method calls" contract; its existing imports are all result types or helpers, none of which appear in the forbidden-class set.

**All ten call sites are refactored through the wrappers.** REST `/research` (both preset and no-preset branches), `/synthesize`, `/reason`, `/synthesize/enhanced`, `/synthesize/p1` (outline + aggregator branches), and MCP `research`, `synthesize` (preset+outline, preset+aggregator, no-preset branches), and `reason` (sources mode) now route through the appropriate wrapper. Seven of the ten refactors are mechanical surface-parity (same observable behavior, hand-rolled verification block replaced by the wrapper-internal finalize call). Three are the real-debt fixes named in **The bugs** above: REST `/research` preset gains verification, REST `/research` no-preset and MCP `research` gain `query_entities` + `sources_text` threading. After Phase 0, every synthesis surface guaranteedly runs the full verifier with entity-coverage active over the post-gate source set, and the cache-only-on-pass invariant is enforced at one site.

**The verdict envelope is extended for the later phases.** `SynthesisVerdict` (in `src/synthesis/output_verifier.py`) adds five fields with backward-compatible defaults: `verdict_class: Literal["pass", "calibrated_gap", "hard_fail"]` (Phase 0 derives this from `hard_failures` shape via `__post_init__` so direct construction can't produce a contradictory state — e.g. `SynthesisVerdict(hard_failures=["x"])` now has `verdict_class == "hard_fail"` rather than the dataclass default `"pass"`; an explicit `"calibrated_gap"` with empty `hard_failures` is preserved as the Phase 1 acknowledged-gap signal), `failure_codes: list[str]` (Phase 1 will populate with `gap_unscoped` / `gap_section_polluted` / `gap_declared_but_section_open` / `gap_group_heading_unsupported`), `warnings: list[VerdictWarning]` (Phase 5a/5b/6 will populate with `coverage_grid_uncited_uncovered_cells`, `uncovered_cell_unacknowledged`, and `tier_insufficient` signals respectively), `diagnostics: VerdictDiagnostics` (field-granular slots for gate diagnostics, tier composition, gap declarations, contracrow result, coverage-grid summary, BM25 mismatch info), and `retry_advice: RetryAdvice | None` (Phase 6 surface-aware caller-action signal). `src/api/schemas.py` adds matching Pydantic schemas (`VerdictWarningSchema`, `VerdictDiagnosticsSchema`, `RetryAdviceSchema`) and extends `SynthesisVerdictSchema` with the same five fields. A new `verdict_to_schema(verdict)` converter in `schemas.py` is the single conversion path; all four REST `verification=` blocks (`/synthesize`, `/reason`, `/synthesize/enhanced`, `/synthesize/p1`) route through it. Existing REST clients that read only `passed` / `hard_failures` / `soft_warnings` observe identical responses.

### Tests

68 new bug-first Phase 0 tests, plus 5 existing test files migrated from `MagicMock()`-shaped synthesis results to real `AggregatedSynthesis` / `OutlinedSynthesis` instances (the prior duck-typed mocks tripped `finalize_synthesis`'s `isinstance` dispatch under the new strict typing). `tests/test_finalization.py` (29 tests) covers the three result-shape normalizers, the soft / hard-fail / clean verdict paths, query-entities short-circuit when pre-extracted, the duck-typed `Source` / `PreGatheredSource` corpus, the new envelope `__post_init__` rules (verdict_class reconciliation across all four `(hard_failures, verdict_class)` combinations), the `verdict_to_schema` round-trip including warnings + diagnostics + retry-advice payloads, and the unsupported-result-type TypeError guard. `tests/test_wrappers.py` (10 tests) covers each wrapper's class-instantiation + method-invocation contract, the `SynthesisInvocationError` raise-before-finalize path on engine error dicts, and the threading of `surface` / `contradiction_result` / `query_entities` into finalize. `tests/test_audit_synthesis_callers.py` (29 tests) covers positive controls for every bypass shape the gate must catch (simple, multiline parenthesized — codex T5 regression, aliased, submodule-pathed, bare-module, dynamic via `getattr` / `globals` / `eval` / `importlib.import_module` / `__import__`, submodule-name alias — codex T1 F2, attribute access — codex T1 F2, subscript access via `vars` / `__dict__` / `locals` — codex T2 F1), negative controls (legitimate `SynthesisStyle` / `PreGatheredSource` / submodule type-only imports), allowlist behavior, the no-finalization-allowlist rule (codex T1 F1), the `src/`-only scope, and the exit-code contract. Full sweep: 518 pass / 52 skip / 0 fail on `local-inference`. On `main` the OpenRouter-client integration tests remain auth-gated, the same as prior releases.

### What did not change

The six MCP tool names + surface contracts (`search`, `research`, `ask`, `discover`, `synthesize`, `reason`), the REST endpoint shapes, the `[N]` citation contract, the preset thresholds, the `RESEARCH_*` environment variables, the `extract_query_entities()` / `verify_synthesis_output()` public signatures, the `annotate_with_verdict()` output format, the cache key fingerprint, the quality gate / contradiction detector / RCS / outline-synthesis / entity-balanced-promotion behavior, and the citation-marker drift warnings. The five later phases (1 entity-section parser → 2a skill layer → 3 provenance tiering → 4 contracrow unification → 5a/b coverage grid → 6 audited preset + retry advice → 7 offline evolution loop) all land on top of this Phase 0 substrate; nothing about them ships today.

---

## v0.3.4 (2026-05-23)

Fixes a false-positive class in the post-synthesis entity-coverage verifier. The verifier extracts candidate entity names from the query and hard-fails the synthesis when it discusses an entity that is absent from every retained source — the hallucination-catch for "the relevance gate filtered the only source for a vendor, but the model wrote about it anyway". The query-entity extractor over-matched: it pulled generic hyphenated compounds (`opt-out`, `real-time`, `pre-recorded`), capitalized common words and language names (`English`), compliance acronyms (`BAA`), and bare query verbs (`Need`), then hard-failed an otherwise-good synthesis whenever one of those pseudo-entities was missing from the post-gate sources. Locked by a codex GPT-5.5 high DESIGN session (`019e5031`) and cleared by a fresh IMPL session (`019e5047`) per the TWO_SESSIONS rule, both with verbatim "zero remaining findings".

This is a backward-compatible patch release. No public signature, configuration, citation contract, or env-var change: `extract_query_entities()` and `verify_synthesis_output()` keep their signatures; the extractor simply returns fewer junk candidates, so the verifier and the gate's entity-balanced promotion both see a cleaner entity set.

### The bug

`extract_query_entities` had two over-matching classes. The hyphenated-identifier shape matched any all-lowercase English compound (`opt-out`, `real-time`, `speech-to-text`) despite its contract of "identifiers with caps or digits", and the capitalized-word shape emitted common words it should have filtered (`English`, `Need`, `BAA`). Every extracted pseudo-entity is treated as hard-fail-eligible by the verifier, so a synthesis that discussed `opt-out` while the retained sources happened not to contain that exact token was hard-failed and relayed with a "Synthesis verification FAILED" header — even though `opt-out` is not a vendor/product/library and its absence is not a hallucination signal.

### What changed

- **The hyphenated shape is gated by a `cap-or-digit` predicate**: a hyphenated candidate is kept only if it carries an uppercase letter or digit (`gpt-4o`, `claude-3-5`, `Nova-3`) or is a curated all-lowercase package name in the new `LOWERCASE_HYPHENATED_TOOL_ALLOWLIST` (`scikit-learn`, `llama-cpp`, `react-dom`, ...). Generic compounds (`opt-out`, `real-time`, `pre-recorded`) are dropped. The pattern uses negative lookarounds instead of `\b` so a 4+-hyphen chain cannot partial-match its prefix, while a trailing sentence period is still allowed (`Nova-3.` matches).
- **The dotted-path shape gets the same boundary**, so it can no longer start after a hyphen and resurrect the suffix of a gated-out compound (`pre-recorded.wav` no longer yields `recorded.wav`).
- **Stopwords gained language names and compliance acronyms** (`English`, `French`, ...; `BAA`, `SOC`, `HIPAA`, `GDPR`, `PCI`, ...), which are subjects of comparison, not vendor entities. Vendor acronyms (`AWS`, `GCP`, `IBM`) stay extractable.
- **Sentence-initial query verbs are stripped before lowercase prose** (`Recommend the best ...` → nothing; `...Nova-3. Need diarization` → drop `Need`). A verb that fronts a capitalized product name (`Review Board`, `Find My Device`) is kept at every position, so it can never degrade into a generic tail bucket that would spuriously satisfy coverage.

### Tests

28 new bug-first tests in `tests/test_entity_extraction_precision.py`: the reported query yields exactly its three real entities; generic compounds / language names / acronyms are dropped; real identifiers (`gpt-4o`, `Nova-3`, `scikit-learn`, `llama-cpp`, ...) still extract; the dotted shape no longer resurrects compound suffixes; sentence-initial verbs strip before lowercase but verb-fronted products survive at every position; the verifier no longer hard-fails on a dropped generic term but still catches a genuine uncovered entity; and the gate's entity-balanced promotion buckets only real entities. Full sweep on `local-inference`: 450 pass / 52 skip / 0 fail (+28 from this fix, no regressions). On `main` the OpenRouter-client integration tests remain auth-gated, the same as prior releases.

### What did not change

The verifier's hard-fail semantics and gap-framing escape hatch, the entity-coverage check itself, the `[N]` citation contract, the preset thresholds, the `RESEARCH_*` environment variables, the MCP tool and REST endpoint surfaces, and the public signatures of `extract_query_entities()` and `verify_synthesis_output()`. Two residuals are documented in code rather than fixed here: a lowercase-plus-digit compound (`tier-2`) still passes the cap-or-digit test, and recovering an entity from a leading imperative (`Evaluate Tavily` → `Tavily`) is deferred to a future typed-entity-metadata layer — both are bounded and neither affects the no-degradation invariant.

---

## v0.3.3 (2026-05-21)

Fixes contradiction detection silently no-op'ing on the configured reasoning model. The contradiction detector was the one structured LLM call left in the synthesis pipeline still using a flat output-token budget; on the 30B reasoning model its chain-of-thought consumed that budget before the structured output landed, so the detector reported a parse failure and surfaced no contradictions — even for the `contracrow` preset whose entire purpose is finding source disagreements. Locked by a codex GPT-5.5 high DESIGN session (`019e48fe`) and cleared by a fresh IMPL session (`019e4904`) per the TWO_SESSIONS rule, both with verbatim "zero remaining findings".

This is a backward-compatible patch release. No public signature, configuration, citation contract, or env-var change: the fix reuses the existing `RESEARCH_LLM_REASONING_HEADROOM` budget helper that the synthesis aggregator, the outline synthesizer, and the relevance scorer already use.

### The bug

`ContradictionDetector.detect` called the LLM with a flat 2000-token output budget under `PARSE_REQUIRED`. On the configured reasoning model (Tongyi-DeepResearch 30B), chain-of-thought consumed that budget, so the structured `TOPIC / POSITION_A / SOURCE_A / ...` blocks arrived truncated or never left the `reasoning` field. The extractor correctly rejected the non-answer (a truncated or reasoning-only response is not a valid parse source), `detect()` returned `parse_failed=True`, and the post-synthesis verifier emitted "contradiction detection could not be parsed — contradictions may exist but were not surfaced". Every other LLM call in the synthesis pipeline already derived a reasoning-aware budget; the contradiction detector was the one that did not.

### What changed

`detect()` now derives the model-aware output budget with the shared `derive_effective_budget(2000, model)` helper: reasoning models get `min(2000 + RESEARCH_LLM_REASONING_HEADROOM, RESEARCH_LLM_MAX_TOKENS)` so chain-of-thought finishes before the structured blocks are emitted, while non-reasoning models keep the flat 2000. The budget is computed at the `detect()` operation boundary and passed explicitly; `_call_llm` stays a raw forwarder. No retry was added, and a parse failure still surfaces as the honest advisory warning rather than falling back to the noisy keyword heuristic — budget starvation was the root cause, and the detector's failure is already advisory (the verifier annotates it), not a silent degradation. The keyword heuristic remains scoped to the transport-error and no-LLM-client paths, unchanged.

### Tests

8 new bug-first tests in `tests/test_contradiction_budget.py`: the reasoning-model budget is derived and passed (`min(2000 + headroom, max_tokens)`); a non-reasoning model keeps the flat 2000; empty and malformed responses stay `parse_failed=True` without invoking the heuristic; a transport exception still degrades to the heuristic; `NO_CONTRADICTIONS` and a well-formed contradiction block behave unchanged; and the fewer-than-two-sources short-circuit makes no LLM call. Full sweep on `local-inference`: 422 pass / 52 skip / 0 fail (+8 from this fix, no regressions). On `main` the OpenRouter-client integration tests remain auth-gated, the same as prior releases.

### What did not change

The contradiction prompt and parser, the `detect()` public signature, the answer-budget base (2000) — and therefore the product behavior for non-reasoning models — the preset thresholds, the `[N]` citation contract, and the `RESEARCH_*` environment variables (the fix reuses the existing `RESEARCH_LLM_REASONING_HEADROOM`; no new setting).

---

## v0.3.2 (2026-05-21)

Hardens the pre-synthesis source-relevance gate (which rejected on-topic sources for verbose multi-sentence queries) and adds an optional `gate_focus` precision lever. The gate work fixes two compounding causes (A2 + Q1) with a safety cap (A1) on the degraded path; `gate_focus` (Q2) lets a caller score source relevance against a short focus string instead of the full query. Each piece was locked by a separate codex GPT-5.5 high DESIGN session per the TWO_SESSIONS rule and reviewed for impl by a fresh session, all cleared with verbatim "zero remaining findings": the scorer-gate hardening (DESIGN `019e4569` Turns 3-5 / IMPL `019e4640`) and `gate_focus` (DESIGN `019e4683` / IMPL `019e469b`). It builds on the scorer-provenance observability (`scorer_path` / `fallback_reason`) shipped earlier.

This is a backward-compatible release. The new configuration is one additive, defaulted setting (`RESEARCH_LLM_SCORING_HEADROOM`); the new response fields are the additive, defaulted `gate_degraded` and `gate_focus`; the new request inputs are the optional `gate_focus` parameter on MCP `synthesize` and the field on REST `/research`, `/synthesize/enhanced`, and `/synthesize/p1`. No public signature, citation contract, or env-var rename.

### The bug

The relevance gate scores each source 0-1 for query relevance, then PROCEED/PARTIAL/REJECTs on the average. For verbose queries it wrongly REJECTed relevant sources because:

1. **The LLM scorer silently fell back to a keyword heuristic.** The configured reasoning model (Tongyi-DeepResearch 30B) ran its chain-of-thought inside a flat 500-token scoring budget, so the per-source score block never landed in `content` (empty or truncated). The extractor returned an empty string, the parsed score count mismatched the source count, and the gate dropped to the keyword heuristic with no retry.
2. **The keyword heuristic diluted with query length.** It scored `matched_terms / len(query_terms)`, so a 38-term brief drove every source's score toward zero while a 4-term query over the same sources passed. Long, on-topic queries were the worst case.

### What changed

**A2 — reasoning-aware scoring budget, a strict-JSON retry, and a count-validated parser.** The scoring `_call_llm` now uses `min(500 + RESEARCH_LLM_SCORING_HEADROOM, RESEARCH_LLM_MAX_TOKENS)` on reasoning models (headroom default 1536; non-reasoning models keep the flat 500), so chain-of-thought finishes before the scores are emitted. On an empty or count-mismatched first attempt, `_score_sources` issues one retry with a strict-JSON directive ("Output ONLY a JSON array of exactly N floats in [0,1]..."); a second failure falls back to the keyword heuristic with provenance `llm_fallback_heuristic`. At most two scoring calls. The rewritten `_parse_scores(response, expected_count)` scans every `[...]` candidate and accepts the first JSON array of exactly `expected_count` values that are *already* in [0,1] — an out-of-range value disqualifies the whole candidate, with no clamp-to-accept — and falls back to a per-line scan that strips a leading enumerator or source-label and prefers a decimal in [0,1] over a bare integer.

**Q1 — a de-diluted keyword heuristic.** The fallback heuristic now scores `1 - exp(-0.25 * matched_core_terms)`, where `matched_core_terms` counts the distinct query terms (minus a dedicated lowercase scoring stopword set, separate from the entity stopword set) matched at a token boundary across title + content. The score no longer depends on query length, so a long brief and a short query over the same relevant sources land in the same band (roughly 0.22 / 0.39 / 0.53 for 1 / 2 / 3 matched terms). It ships with the current preset thresholds; threshold recalibration against a fixture corpus is tracked separately.

**A1 — an evidence-gated rescue on the degraded path, plus a `gate_degraded` signal.** When the LLM scorer has failed (`scorer_path == "llm_fallback_heuristic"`) and the keyword-heuristic average would force a REJECT, the gate now retains the sources that individually clear the pass threshold — a PARTIAL over a strict subset — instead of discarding everything; when no source clears it, the REJECT stands (fail-closed). The rescue is scoped to the degraded fallback only: a confident LLM REJECT and the primary `heuristic_only` path are untouched. A new `gate_degraded: bool` (default `False`) is set on every `llm_fallback_heuristic` result and surfaced so consumers know the keyword heuristic produced the scores — as a field on the REST `QualityGateSchema` (`/research`, `/synthesize/enhanced`, `/synthesize/p1`) and as a one-line caveat in the MCP `synthesize` markdown.

**Q2 — an optional `gate_focus` precision lever.** `SourceQualityGate.evaluate` / `evaluate_sync`, the MCP `synthesize` tool, and the three gated REST endpoints (`/research`, `/synthesize/enhanced`, `/synthesize/p1`) accept an optional `gate_focus`. When set, source relevance is scored against the focus instead of the (possibly verbose) full query — both the LLM scorer and the keyword heuristic judge against it. The full query still drives entity extraction, the REJECT search suggestions, and the post-synthesis verifier. Entity-balanced promotion is skipped under an active focus: it ranks rejected sources by full-query entity centrality with no focus-relevance floor, so under a focus it could otherwise resurrect a vendor-central but focus-irrelevant source and defeat the narrowing. The applied focus is echoed back for observability — `QualityGateResult.gate_focus`, the REST `QualityGateSchema`, the MCP `quality_gate` metadata, and a one-line caveat on the success / REJECT / zero-good render paths. The MCP `synthesize` cache key appends the normalized focus only when one is active, so existing unfocused cache entries still hit. `gate_focus` is never auto-derived; omitted / None / whitespace is byte-identical to prior behavior.

### Tests

30 new regression tests for the gate hardening, written bug-first: `tests/test_a2_scorer_hardening.py` (14), `tests/test_q1_heuristic_dedilution.py` (7), `tests/test_a1_evidence_gated_rescue.py` (9). They assert directly at `_score_sources` (call count, `scorer_path`, budget) so an A1 rescue cannot mask an A2 regression, plus parser edge cases, length-independence of the heuristic, and the rescue / fail-closed / `gate_degraded` matrix across all scorer paths. `tests/test_p0_enhancements.py` recalibrated one heuristic-evaluation assertion onto the comprehensive-preset path. A further 12 cover `gate_focus` in `tests/test_q2_gate_focus.py`: both scorers judge against the focus; entity-balanced promotion runs without a focus but is skipped under one; the echo lands on every result branch including REJECT and zero-good; the cache discriminator separates focused from unfocused while leaving the unfocused key unchanged; `evaluate_sync` symmetry; whitespace falls back to no-focus. Full sweep on `local-inference`: 414 pass / 52 skip / 0 fail. On `main` the integration tests that construct an OpenRouter client require a configured LLM endpoint, the same auth-gated tests as prior releases.

### What did not change

The preset thresholds (benchmark recalibration against a fixture corpus is still deferred), the post-synthesis verifier (it still scores entity coverage against the full query, unaffected by `gate_focus`), the `[N]` citation contract, the `RESEARCH_*` environment variables apart from the additive `RESEARCH_LLM_SCORING_HEADROOM`, and the existing MCP tool / REST endpoint surfaces apart from the additive optional `gate_focus` inputs and the additive `gate_degraded` / `gate_focus` response fields.

---

## v0.3.1 (2026-05-18)

Closes two BACKLOG items from the v0.3.0 ship cycle: F5 single-word lowercase tool detection in the query-entity extractor, and abbreviation-aware sentence splitting in the post-synthesis verifier. Both were tracked-not-fixed during v0.3.0 because they sat outside the citation-contract unification scope. Locked architecturally by a separate codex GPT-5.5 high DESIGN session (`019e3a66-313d-7121-b52f-541165732859`, single-turn, NONCE `codex-design-items-6-7-2026-05-18-7e3a9c4b`) per the TWO_SESSIONS rule, then reviewed for impl by the same continuous adversarial-review session that cleared v0.2.0 through v0.3.0 (`019e395a-8fe7-7e00-ad24-05e20fdb2e1a`).

This is a backward-compatible patch release. Public signatures of `extract_query_entities()` and `verify_synthesis_output()` are unchanged. The change touches user-visible verifier behavior (fewer false-fails on abbreviation-heavy synthesis output, more legitimate hard-fails on lowercase-tool comparison queries that previously slipped through with zero entities), which is why the version bumps rather than rides as a silent cleanup.

### What changed

**`extract_query_entities` adds a curated lowercase-tool allowlist.** Shape 5 closes the F5 gap codex documented at Turn 2 of v0.2.x review: a query like `compare bun vs npm` used to return an empty entity list because none of the four existing shapes (capitalized words, internal-cap identifiers, hyphenated identifiers, dotted module paths) caught single-word lowercase tools. The verifier's entity-coverage check then had nothing to verify, and the quality gate's entity-balanced promotion had nothing to promote. The new `src/synthesis/entity_allowlist.py` module carries two frozensets: `LOWERCASE_TOOL_ALLOWLIST` for always-safe names (`bun`, `npm`, `deno`, `pnpm`, `pip`, `yarn`, `cargo`, `docker`, `kubectl`, ...) and `CONTEXTUAL_LOWERCASE_TOOL_ALLOWLIST` for names that collide with ordinary English (`uv`, `go`, `rust`, `tar`, `make`, `mix`, `gem`, `swift`, `crystal`). The contextual tier only fires when the query also carries a technical/comparison cue (`compare`, `vs`, `install`, `runtime`, ...) or when shapes 2-4 (the inherently tech-shaped shapes) found a tech entity. Without that gating, `remove rust from metal` and `how to go faster` would mis-extract. Codex Turn 10 caught a regression where Shape 1 capitalized proper nouns like `Bob` or `Taylor Swift` were enabling the contextual tier, and the fix narrows the enabler to shapes 2-4 only.

**Detection is case-sensitive and respects hyphen/dot dedupe.** Shape 5 pattern `(?<![A-Za-z0-9_.\-])[a-z]+(?![A-Za-z0-9_.\-])` matches only the exact lowercase form, so `PIP` (the proper noun) stays as a Shape 1 entity rather than lowercase-folding to the Python installer. The negative lookbehind and lookahead exclude any letter, digit, dot, hyphen, or underscore on either side of the candidate, so `pip` inside `pip-tools` does not re-emit. Shape 3 already covers the hyphenated form. The standalone `pip` in `pip-tools is a wrapper around pip` still emits because the second occurrence is its own token.

**Post-synthesis sentence splitter no longer breaks at abbreviation periods.** `src/synthesis/sentence_utils.py` adds `protect_abbreviations()` / `restore_abbreviations()` / `split_sentences()` helpers. The protection step replaces the `.` characters inside known English abbreviations (`U.S.`, `U.K.`, `e.g.`, `i.e.`, `etc.`, `vs.`, `cf.`, `Mr.`, `Mrs.`, `Dr.`, `Prof.`, `Inc.`, `Ltd.`, `Ph.D.`, `M.D.`, `No.`, `a.m.`, `p.m.`, `et al.`, ...) with a private sentinel `\x00`, splits on the remaining terminators, then restores the sentinels back to `.`. Casing is preserved. The verifier's `_output_acknowledges_gap` helper now uses `split_sentences()` instead of the local `_SENTENCE_SPLIT` regex, so a sentence like `no source for U.S. market coverage of LinkUp` stays intact rather than splitting at `U.S.` into two fragments where the gap-framing phrase ends up in one half and the entity in the other.

**`verification.py:extract_claims_with_citations` gets the same abbreviation protection.** The claim-extraction regex `([^.!?]+[.!?])\s*\[(\d+)\]` had the same truncation bug: a synthesis line `The U.S. has X.[1]` extracted only ` has X.` as the claim because the regex broke at the first period. Wrapping the regex match in `protect_abbreviations()` / `restore_abbreviations()` (in-function import to avoid module-load coupling) preserves the full claim text.

**Verifier policy stays fail-closed.** Codex's Turn 3 verdict ("fail-closed is correct for the verifier" — false-fail preferred over false-pass) holds. The fix is not a policy relaxation; it makes sentence segmentation precise enough that hard-failures point at real defects rather than splitter artifacts.

### Tests

58 new regression tests in `tests/test_codex_items_6_7_cleanup.py`. Item 7 coverage: shape 1-4 regressions; always-safe lowercase detection for `bun`/`npm`/`deno`/`pnpm`/`pip`; contextual tier suppressed without cues; contextual tier enabled by `compare`/`vs`/`install`/`runtime` cues; contextual tier enabled by a shape 2-4 tech entity; case sensitivity (`PIP` not lowercase-folded); dedupe against existing entities; no bare emission inside hyphenated/dotted matches; verifier hard-fail integration for `compare bun vs npm` with uncovered `npm`; and Q18 + Turn 10 negative regression coverage for `what did Bob make for dinner?` / `how does Alice go faster?` / `did Taylor Swift make an announcement?` / `remove rust from metal`. Item 6 coverage: `protect_abbreviations` / `restore_abbreviations` roundtrip + case preservation + case-insensitive matching; `split_sentences` empty input + non-abbreviation parity + `U.S.` / `e.g.` / honorifics not breaking; verifier integration false-fail elimination per Q6 (3 abbreviation classes) with sources_text explicitly NOT containing the entity so the gap-framing branch runs; verifier integration false-pass guards per Q18 (3 paired abbreviation/entity sentences); claim extractor preserving `U.S.` / `e.g.` / `Mr.` abbreviations.

The prior `test_extract_entities_known_limitations_documented` in `tests/test_codex_t1_fixes.py` inverted: it used to assert `bun`/`npm`/`deno` were NOT extracted as proof of the F5 limitation; the renamed `test_extract_entities_lowercase_tools_now_detected_post_items_6_7` now asserts they ARE extracted.

Full sweep: 364 pass / 52 skip / 0 fail on both branches (delta from v0.3.0 + post-cleanup baseline: +58 new tests, no regressions).

### What did not change

The verifier's hard-fail semantics, the entity-coverage check's escape hatch, the citation-contract `[N]` shape from v0.3.0, the `RESEARCH_*` environment variables, the MCP tool surface, the REST endpoint surface, and the public function signatures of `extract_query_entities()` and `verify_synthesis_output()`. This is a behavior refinement at two narrow seams, not an API change.

---

## v0.3.0 (2026-05-18)

Unifies the two citation contracts that the synthesis stack carried in parallel since the engine and aggregator paths landed in different releases. Locked architecturally by a separate codex GPT-5.5 high DESIGN session (`019e39f7-33ab-7691-ac6d-30c0804b6cdc`, single-turn), then reviewed for impl by the same continuous adversarial-review session that cleared v0.2.0 through v0.2.2 (`019e395a-8fe7-7e00-ad24-05e20fdb2e1a`).

This is the v0.3.0 minor bump because the citation field shape on `mcp__research` and REST `/research` no-preset changes in a way that breaks any caller relying on the old `[xx_<hex>]` contract.

### What changed

**`SynthesisEngine` now speaks the same `[N]` citation contract as everything else.** The aggregator and outline-guided paths have used `[N]` numeric markers since they landed; the engine path (which powers `mcp__research` and REST `/research` no-preset) was the lone holdout, prompting the model for `[source_id]` markers (literal connector hashes like `[tv_a1b2c3d4]`) and parsing them with an inline regex at `src/synthesis/engine.py:128`. After v0.3.0, a caller hitting both surfaces sees the same shape in both outputs.

The migration touches four layers in lockstep. `RESEARCH_SYSTEM_PROMPT` in `src/synthesis/prompts.py` now embeds the shared `CITATION_FORMAT_GUIDE` (the same guide v0.2.2 wired into the aggregator and outline templates), and `build_research_prompt()` renders source blocks as `[1]`, `[2]`, ... so the IDs the model sees match the IDs it is asked to cite back. The engine drops its inline regex in favor of `extract_numeric_citations()` from `src/synthesis/citations.py`, which gained a `CitationSource` protocol and `getattr` fallbacks so it works against both `connectors.base.Source` (engine path, has `.id`, no `.origin`/`.source_type`) and `synthesis.aggregator.PreGatheredSource` (aggregator path, has `.origin`/`.source_type`, no `.id`).

**Citation dicts have a canonical shape across every surface.** Each citation dict now carries seven keys: `number: int`, `id: str` (always `str(number)`, kept string-typed for back-compat), `source_id: str | None` (connector trace like `"tv_a1b2c3d4"` when available), `title`, `url`, `origin`, `source_type`. The two type-divergent fields fall back to `None` when the underlying source does not carry them. `CitationSchema` in `src/api/schemas.py` mirrors the dict: `number` and `source_id` are new fields, `id` retains its string type but its value migrates from connector hash to numeric string.

**`src/synthesis/enhanced.py` is deleted.** A grep at design lock time found no importer in `src`, in tests, in docs, or in `__init__.py`. The file was 677 lines of `[source_id]`-based passage machinery (`EnhancedSynthesizer`, source-id-keyed EVIDENCE blocks, source-id-tagged passages) sitting in-tree but never reachable. The `/synthesize/enhanced` REST route still works as before — it has been built on `SynthesisAggregator` since P0 landed, not `EnhancedSynthesizer`.

**Verifier soft warnings surface citation marker drift.** `output_verifier` now calls `detect_legacy_markers()` and `detect_mixed_markers()` from `src/synthesis/citations.py` and appends a soft warning when the LLM emits the old `[xx_<hex>]` markers despite being prompted for `[N]`, or when it mixes both contracts in a single response. The existing hard-fail at `cited_count == 0` still fires for legacy-only output (because numeric extraction returns zero), and the new soft warning is the diagnostic that explains why.

### Tests

Twenty-eight new regression tests in `tests/test_codex_t8_v030_citation_unification.py` cover the `CitationSource` duck-typing across both source types, the canonical dict shape, drift detection helpers, the engine end-to-end with mocked LLM output, the extended `CitationSchema`, verifier soft warnings on legacy-only and mixed marker output, and a regression asserting `enhanced.py` stays deleted. `tests/test_synthesis.py` reworked to assert the v0.3.0 contract (the prior asserts on `[source_id]` and `[xx_<hex>]` regex were locking the contract this release deletes). `tests/test_codex_t5_citation_extraction.py` updated to match the new seven-key canonical dict shape. `tests/test_cache.py::test_research_tool_signature` mock updated to return the canonical dict shape. Full sweep on the v0.3.0 source tree: 308 passing, 38 skipped, 7 pre-existing LLM-auth failures unchanged from the v0.2.2 baseline (integration tests that need a configured LLM endpoint).

### Migration notes

This is a breaking change for two surfaces. Plan the upgrade if you hit either.

**`mcp__research` and REST `/research` no-preset:** the rendered citation markers change from connector hashes to numeric markers. Any text-level parser that grepped for `\[([a-z]{2}_[a-f0-9]+)\]` against MCP or REST output will see zero matches against v0.3.0 output. The structured citation field on REST also changes: `citation.id` was `"tv_a1b2c3d4"` and is now `"1"`. The connector hash moves to a new `citation.source_id` field. Callers that pattern-matched on `citation.id.startswith("tv_")` to identify Tavily-origin citations should read `citation.source_id` instead.

The shape change on the JSON envelope is additive at the schema level (`number` and `source_id` are new optional fields with sensible defaults), but the value of the existing `id` field is the breaking part. There is no opt-out flag; the design intentionally avoided a permanent dual-emit surface.

REST `/synthesize`, `/synthesize/enhanced`, and `/synthesize/p1`, and MCP `synthesize` already used the `[N]` contract end to end; this release surfaces the `number` and `source_id` fields on those responses too. Existing callers see the same `id` values they always did (numeric string), plus the new fields.

If a downstream consumer breaks unexpectedly, the rollback path is a coordinated revert across `engine.py`, `prompts.py`, `citations.py`, `schemas.py`, `routes.py`, `mcp_server.py`, and the test files. Reverting one file is unsafe because prompt labels and extractors must agree on the same contract.

## v0.2.2 (2026-05-18)

Slice 1 of the post-v0.2.1 BACKLOG cleanup, scoped to three surgical fixes that fit the codex review loop without architectural reshape. Closes another turn of the same codex GPT-5.5 high session `019e395a-8fe7-7e00-ad24-05e20fdb2e1a` (Turn 7) with verbatim "zero remaining findings".

### What changed

**`Contradictions Detected` no longer renders empty stanzas.** The contradiction parser previously appended a placeholder when the LLM emitted a block where `TOPIC:` appeared only as a prose substring, producing `- **Unknown** (moderate):  vs ` in the rendered output (visible on both controlled fixtures and live calls during the v0.2.1 re-test). `_parse_contradictions` now rejects any block missing topic, position_a, or position_b. The MCP render site at `src/mcp_server.py:462` carries a defense-in-depth guard so any malformed `Contradiction` slipping through a different code path (heuristic detector, future caller) also drops cleanly.

**Synthesis prompts now embed a shared citation format guide.** Every prompt that asks the model for inline `[N]` citations (five aggregator styles plus the outline `SECTION` and `REFINE` templates) imports `CITATION_FORMAT_GUIDE` from `src/synthesis/citations.py`. The guide carries three worked examples (single, multi, and co-citation) plus explicit negative examples disambiguating from the `[xx_hex]` format the legacy `SynthesisEngine` path uses. The prior single-sentence instruction (`Use [1], [2], etc.`) was thin enough that smaller models occasionally drifted to `(Author 2024)` or numbered footnotes; the worked examples tighten format compliance without changing any preset behavior. `OUTLINE_PROMPT` is intentionally untouched, since it produces section headings, not citations.

**REST `/research` honors REJECT and PARTIAL-with-zero-good.** The endpoint silently fell through both verdicts since v0.2.0, running synthesis over the same sources the quality gate had just rejected. It now short-circuits with a `Source quality insufficient` response on REJECT (sources all below the reject threshold) and on PARTIAL where no source cleared the pass threshold. Mirrors the v0.2.0 fix already in `/synthesize/p1` and `/synthesize/enhanced`.

### Tests

Fourteen regression tests added in `tests/test_codex_t7_v022_fixes.py`, covering the six contradiction parser edge cases (empty topic, empty position_a, empty position_b, topic-as-prose-substring, fully-populated positive control, mixed-validity); the renderer guard sanity check; four prompt-content assertions for the citation guide; and three REST `/research` integration tests using a mocked `SearchAggregator` + `SourceQualityGate` to confirm REJECT and PARTIAL-zero-good short-circuit before synthesis runs, plus a negative control proving PARTIAL with at least one good source still synthesizes over the good source set only. Full sweep: 126 passing, 7 skipped (LLM-required, unchanged from prior baseline).

### Migration notes

Zero caller-visible API changes for legitimate inputs. Two behavior shifts worth noting:

- Callers that previously got placeholder `- **Unknown** (moderate):  vs ` entries in MCP `synthesize` output will no longer see them. The corresponding REST `/research` and `/synthesize/p1` response field `contradictions` may also be shorter (rejected entries dropped). If any downstream consumer counted contradictions for telemetry, expect the count to be lower-but-truer.
- Callers hitting REST `/research` with a preset (`comprehensive`, `contracrow`, `academic`) and source sets that the quality gate would reject will now receive a `Source quality insufficient` response instead of partial synthesis output. Treat as signal: gather better sources, then re-call. Presets with `run_quality_gate=False` (`fast`, `tutorial`) are unaffected.

The `[xx_hex]` citation format used by `SynthesisEngine` (powering `mcp__research` and REST `/research` no-preset path) remains untouched. Unifying with `[N]` is tracked as v0.3.0 — that's an architectural decision deserving a codex DESIGN pass per the canon-architecture rule.

## v0.2.1 (2026-05-18)

Closes 2 additional turns (5-6) of the same codex GPT-5.5 high session `019e395a-8fe7-7e00-ad24-05e20fdb2e1a`, again with verbatim "zero remaining findings". Real-world end-to-end testing of the research-workflow skill against the live MCP after v0.2.0 ship surfaced a citation extraction parity drift between MCP and REST that had been latent since the outline-guided synthesis pipeline landed.

### What was broken

MCP `synthesize` with any preset that has `use_outline=True` (`comprehensive`, `academic`, `tutorial`) hard-failed the verifier with "cites none of N provided sources" even when the LLM emitted valid `[N]` citation markers in its output. The OutlinedSynthesis dataclass has no `citations` field, and the MCP wrapper computed `cited_count = len(result.citations) if getattr(...)` which returned zero for every outline result. REST `/synthesize/p1` had parity (it called `_extract_citations_from_content` after outline) but MCP did not.

Real-world impact: any caller using `preset="comprehensive"` over a news-style or narrative-prose source set saw the failure consistently. Aggregator-path presets (`contracrow`, `fast`) were unaffected because the aggregator extracts citations internally.

### What changed

A shared `extract_numeric_citations()` resolver lives in the new `src/synthesis/citations.py`. The aggregator and REST extractors now delegate to it, removing prior subtle divergence (aggregator used 0-indexed bounds; REST used 1-based; results identical for valid input but the unified rule is the REST style which matches the source formatter at `source_formatting.py`).

MCP `synthesize` (preset path) now normalizes citations before building the footer and computing `cited_count`:

```python
result_citations = getattr(result, "citations", None)
if not result_citations:
    result_citations = extract_numeric_citations(result.content, processed_sources)
```

Aggregator-path callers fall through to `result.citations` and pay zero extra cost. Outline-path callers get the parity fix that REST had all along.

### Tests

12 regression tests added in `tests/test_codex_t5_citation_extraction.py`, covering the unit resolver (happy path, dedup, out-of-range, empty inputs, zero-index) plus the headline MCP-level regression: `preset="comprehensive"` with mocked outline content containing `[1][2][3]` must pass verifier and render a citations footer; same preset with no `[N]` must still hard-fail and must not cache. Full sweep: 112 passing, 7 skipped (LLM-required, unchanged from prior baseline).

### Migration notes

Zero caller-visible API changes. Callers that previously got the "cites none" verifier failure on outline presets now get a clean synthesis with a populated citations footer. No prompt changes, no schema changes, no preset behavior changes.

The `[xx_<hex>]` citation format used by `SynthesisEngine` (powering `mcp__research` and REST `/research` no-preset) is untouched. That surface uses a different prompt and a different ID scheme; unifying the two contracts is tracked as a v0.2.2+ candidate.

## v0.2.0 (2026-05-18)

Closes 4 turns of adversarial code review by codex GPT-5.5 high (session `019e395a-8fe7-7e00-ad24-05e20fdb2e1a`, cleared with verbatim "zero remaining findings"). The synthesis pipeline gained two new safety contracts and several latent bug-fixes that affect MCP `synthesize` callers.

### Behavior changes operators will hit

The MCP `synthesize` tool's `style` parameter default changed from `"comprehensive"` to `None`. When `style` is omitted and a `preset` is provided, the preset's own style now wins (`contracrow` → COMPARATIVE, `academic` → ACADEMIC). Previously `style` defaulted to the string `"comprehensive"`, which silently overrode every preset's intended style. The documented call shape `synthesize(query, sources, preset)` was always taking the wrong style. Callers that pass `style` explicitly are unaffected.

The pre-synthesis relevance gate now short-circuits on REJECT and on PARTIAL with zero passed sources. Previously REJECT silently fell through and synthesis ran over all original sources; PARTIAL with empty `good_sources` fell back to all original sources too. Both cases now return a `## Source quality insufficient` block without invoking the synthesizer. Output is not cached; re-call with better sources rather than retrying the same set. The REST `/synthesize/enhanced` and `/synthesize/p1` routes mirror this behavior.

The post-synthesis verifier gained an entity-coverage check. When the synthesis discusses entities from the query that are absent from every retained source, the verifier hard-fails the output. Exception: if the synthesis frames the gap in the same sentence as the uncovered entity ("we have no source available for X", "not in the gathered sources", "could not find", etc.), the verifier downgrades to a soft warning. This catches the hallucination class where the gate filters all sources for one named entity and the LLM writes about it anyway from prior knowledge.

### Per-preset gate config

`SynthesisPreset` gained three optional fields: `quality_gate_reject_threshold`, `quality_gate_pass_threshold`, and `quality_gate_entity_balanced`. The `comprehensive` and `contracrow` presets relax thresholds to 0.2 / 0.4 (from class defaults 0.3 / 0.5) and enable entity-balanced promotion. Multi-vendor comparison queries scored at ~0.4 under the scalar relevance scorer, so the old thresholds rejected legitimate per-vendor sources. Other presets keep class defaults.

Entity-balanced promotion: when the gate filters sources from a multi-entity comparison query, the gate promotes the highest-centrality rejected source per uncovered entity. Centrality favors title matches (3.0) over body density (1.0 base + 0.5 per additional mention, capped at 3.0). Promotion threshold is `>= 2.0`, so one-off incidental mentions do not promote. `apply_overrides()` preserves the new fields.

### Internals

The LLM source-scoring window expanded from 300 to 1500 chars; the prior cap silently truncated relevant evidence in longer sources. Entity matching uses token-boundary regex throughout (so `Exa` no longer matches `example`). The query-entity extractor handles four shapes: capitalized words, lowercase-with-internal-caps (`vLLM`, `iOS`), hyphenated identifiers (`gpt-4o`, `claude-3-5`), and dotted module paths (`llama.cpp`). Single-word lowercase tools (`bun`, `npm`) remain undetected; callers needing precision should pass entities out-of-band.

### Tests

43 regression tests added in `tests/test_codex_t1_fixes.py` covering the new contracts and bug-fixes. Full sweep: 100 passing, 7 skipped (LLM-required, unchanged from prior baseline).

### Migration notes

No required code changes for existing callers. Two behavior shifts worth knowing:

- Callers that omit `style` and pass a `preset` will see the preset's intended style applied (this was the documented behavior all along; previously a bug). If you relied on the silent default override, pass `style="comprehensive"` explicitly.
- Callers that previously got partial synthesis output over gate-rejected sources will now see a `## Source quality insufficient` response instead. Treat as signal: gather better sources, then re-call.

## v0.1.0

Initial release.
