# News Analyzer

> Paste a link or a topic. Get a bias score, both readings of the story, and the receipts.

A small Python app that takes a news URL or a search phrase, reads the coverage, and reports three things: **how the story leans**, a **left** reading and a **right** reading of the same facts, and the **sources** it actually read.

Built with [NiceGUI](https://nicegui.io) — a Python UI in the browser, no frontend build step.

> **Note on the repo name:** this repo is called `arjunatharvagupta-sys.github.io`, but it is a Python application, not a static site. Nothing is served from GitHub Pages here. The name is historical.

## What it does

1. **You give it input** — a URL to a specific article, or a topic to search.
2. **It gathers coverage** — your input is condensed into a news query (80 tokens), then a topic goes through Google News via SerpApi (up to 6 recent results), while a URL is fetched and parsed directly with BeautifulSoup. Article text is combined up to ~18k characters.
3. **It scores the framing** — a classifier call rates the coverage from **−1.0 (left)** through **0 (centre)** to **+1.0 (right)**, rendered as a blue→grey→red gradient bar with a marker at the score, plus the number itself.
4. **It asks for two readings** — separately prompted for a left-wing and a right-wing perspective, each producing three short bullets plus a paragraph on *why someone might hold that view*.
5. **You get cards** — bias meter, right summary (red), left summary (blue), sources (amber). Source links open in a new tab.

The layout is deliberately symmetrical. The point isn't which card you agree with; it's seeing the same facts arranged two ways, with the score on top and the source list underneath as the audit trail.

## Run it

```bash
pip install nicegui requests beautifulsoup4

export OPENROUTER_API_KEY="sk-or-v1-..."   # your own key
export SERPAPI_API_KEY="..."                # your own key

python main.py
```

NiceGUI opens the app in your browser on its default port (8080).

A missing key degrades the app rather than crashing it: `get_response` returns an empty string and the news search returns nothing. Without a key, a **topic** run produces the "Unable to fetch content from sources" placeholder at a bias of 0.00, while a **URL** run still fetches the article — that needs no key — and renders real source text with plain summaries and the canned why-paragraphs below.

Get keys from [OpenRouter](https://openrouter.ai/keys) and [SerpApi](https://serpapi.com/manage-api-key).

`main.py` ships with placeholders rather than keys — `sk-or-v1-REPLACE_WITH_YOUR_OPENROUTER_KEY` and `REPLACE_WITH_YOUR_SERPAPI_KEY`. Export the variables above — they take precedence. Don't paste a key into `main.py`: it is tracked, so a key edited in there is a key committed.

### Configuration

| Variable | Used for | Notes |
|---|---|---|
| `OPENROUTER_API_KEY` | Bias score, summaries, explanations | Free-tier model (`google/gemma-3n-e2b-it:free`) |
| `SERPAPI_API_KEY` | Google News search | Free tier has a monthly search cap |

Both are read from the environment — **never commit them.** If you fork this, rotate anything that has ever been in a commit; removing a key from the latest version does not remove it from history.

## How it's put together

`analyze_from_input` is the whole pipeline. It makes **six** model calls per run — the first turns your input into a news query, so it runs on URL input too:

| Call | Purpose | Token cap |
|---|---|---|
| Search query | Topic or article title → 2–6 word news query | 80 |
| Bias classifier | Content → one number, −1.0 … +1.0 | 50 |
| Right summary | Content → exactly 3 bullets, right-wing framing | 220 |
| Left summary | Content → exactly 3 bullets, left-wing framing | 220 |
| Right "why" | One paragraph, max ~120 words | 300 |
| Left "why" | One paragraph, max ~120 words | 300 |

| Function | Job |
|---|---|
| `get_response` | One chat completion against OpenRouter, temperature 0.3 |
| `serpapi_search_news` | Google News query → title / link / source tuples |
| `fetch_article` | Fetch a URL, strip scripts and nav, return readable paragraphs |
| `combine_texts_from_urls` | Merge several sources into one bounded text block |
| `safe_extract_float` | Pull the bias number out of the reply; default 0.0 if it rambles |
| `simple_summarize` | Extractive fallback — the three longest sentences, labelled by leaning |
| `looks_like_need_text` | Spots a refusal ("please provide the text") so the fallback can take over |
| `ai_echoes_text` | Spots a reply that just quotes the source instead of summarising it |
| `render_results` | The bias bar, the two summary cards, the source list |

Everything is synchronous and single-user. There is no database, no session, no stored history — close the tab and it's gone.

## Limits worth knowing

- **The bias score is model judgement, not measurement.** It's one classifier call over the first ~3,000 characters. It can be confidently wrong, and it says nothing about whether the reporting is accurate.
- **Summaries are usually generated, sometimes extracted.** If the model returns nothing, refuses, or just echoes the article, `simple_summarize` takes over: it picks the three longest sentences and labels them `(Left-leaning)` / `(Right-leaning)`. In that case both cards hold *the same three sentences* under different labels — the two readings collapse into one, and the source list is the only part worth trusting.
- **The free model is small.** Longer articles are truncated, and quality drops on dense policy pieces.
- **No caching.** Every run re-queries SerpApi and re-reads the article, so repeat runs cost quota and can return different numbers.
- **Not a fact-checker.** It doesn't verify claims, score outlets, or measure framing across a corpus.

## Files

| File | What it is |
|---|---|
| `main.py` | The whole app — UI, search, fetch, five model calls, rendering (335 lines) |
| `.vscode/settings.json` | Editor setting for the Python environment |

## License

Personal project. Summaries and scores are model output; linked articles belong to their publishers.
