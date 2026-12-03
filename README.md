# News Analyzer

> Paste a link or a topic. Get both sides — and the receipts.

A small desktop app that takes a news URL or a search phrase, reads the coverage, and lays out two readings of the same story side by side: a **left** summary and a **right** summary, each with a one-line *why this view*, followed by the actual sources it drew from.

Built with [NiceGUI](https://nicegui.io) — a Python UI in the browser, no frontend build step.

> **Note on the repo name:** this repo is called `arjunatharvagupta-sys.github.io`, but it is a Python application, not a static site. Nothing is served from GitHub Pages here. The name is historical.

## What it does

1. **You give it input** — a URL to a specific article, or a topic to search.
2. **It gathers coverage** — a topic goes through Google News (via SerpApi, up to 6 recent results); a URL is fetched and parsed directly with BeautifulSoup.
3. **It reads the article** — main text extracted, up to 20 paragraphs, boilerplate stripped.
4. **It asks for two readings** — the model is prompted separately for a left-leaning summary and a right-leaning summary, each followed by a short justification of what that framing emphasises and omits.
5. **You get cards** — left summary (blue), right summary (red), sources (amber), and the source links open in a new tab.

The layout is deliberately symmetrical. The point isn't which card you agree with; it's seeing the same facts arranged two ways, with the source list underneath as the audit trail.

## Run it

```bash
pip install nicegui requests beautifulsoup4

export OPENROUTER_API_KEY="sk-or-v1-..."
export SERPAPI_API_KEY="..."

python main.py
```

NiceGUI opens the app in your browser. Both keys are required for the analysis path: without them the app still starts, but `get_response` returns an empty string and the search returns no results, so the cards come up blank.

Get keys from [OpenRouter](https://openrouter.ai/keys) and [SerpApi](https://serpapi.com/manage-api-key).

### Configuration

| Variable | Used for | Notes |
|---|---|---|
| `OPENROUTER_API_KEY` | Summarisation | Free-tier model (`google/gemma-3n-e2b-it:free`) |
| `SERPAPI_API_KEY` | Google News search | Free tier has a monthly search cap |

Both are read from the environment — **never commit them.** If you fork this, rotate anything that has ever been in a commit; removing a key from the latest version does not remove it from history.

## How it's put together

| Function | Job |
|---|---|
| `get_response` | One chat completion against OpenRouter, 600-token cap, temperature 0.3 |
| `serpapi_search_news` | Google News query → title / link / source tuples |
| `fetch_article` | Fetch a URL, strip scripts and nav, return the readable paragraphs |
| `analyze_from_input` | Orchestrates: search or fetch → three model calls → one result object |
| `show_loading_dialog` / `render_results` | The "Gathering sources and analyzing" overlay, then the card layout |

Everything is synchronous and single-user. There is no database, no session, no stored history — close the tab and it's gone.

## Limits worth knowing

- **Summaries are generated, not retrieved.** The model is asked to characterise left and right framings; it can flatten nuance or invent emphasis. The source list is the part you can check.
- **The free model is small.** Longer articles get truncated to the token cap, and quality drops noticeably on dense policy pieces.
- **No caching.** Every run re-queries SerpApi and re-reads the article, so repeated runs cost quota and can return different summaries.
- **Not a bias detector.** It doesn't score outlets or measure framing; it produces two summaries and shows its sources.

## Files

| File | What it is |
|---|---|
| `main.py` | The whole app — UI, search, fetch, model calls (330 lines) |
| `.vscode/settings.json` | Editor setting for the Python environment |

## License

Personal project. Summaries are model output; linked articles belong to their publishers.
