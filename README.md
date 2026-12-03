# News Analyzer

> Paste a link or a topic. Get a bias score, both readings of the story, and the receipts.

A small desktop app that takes a news URL or a search phrase, reads the coverage, and reports three things: **how the story leans**, a **left** reading and a **right** reading of the same facts, and the **sources** it actually read.

Built with [NiceGUI](https://nicegui.io) — a Python UI in the browser, no frontend build step.

> **Note on the repo name:** this repo is called `arjunatharvagupta-sys.github.io`, but it is a Python application, not a static site. Nothing is served from GitHub Pages here. The name is historical.

## What it does

1. **You give it input** — a URL to a specific article, or a topic to search.
2. **It gathers coverage** — a topic goes through Google News (via SerpApi, up to 6 recent results) and a short query-generation call; a URL is fetched and parsed directly with BeautifulSoup. Article text is combined up to ~18k characters.
3. **It scores the framing** — a classifier call rates the coverage from **−1.0 (left)** through **0 (centre)** to **+1.0 (right)**, rendered as a blue→grey→red gradient bar with a marker at the score, plus the number itself.
4. **It asks for two readings** — separately prompted for a left-wing and a right-wing perspective, each producing three short bullets plus a paragraph on *why someone might hold that view*.
5. **You get cards** — bias meter, right summary (red), left summary (blue), sources (amber). Source links open in a new tab.

The layout is deliberately symmetrical. The point isn't which card you agree with; it's seeing the same facts arranged two ways, with the score on top and the source list underneath as the audit trail.

## Run it

```bash
pip install nicegui requests beautifulsoup4

export OPENROUTER_API_KEY="sk-or-v1-..."
export SERPAPI_API_KEY="..."

python main.py
```

NiceGUI opens the app in your browser on its default port (8080).

Both keys are required for the analysis path. Without them the app still starts; `get_response` returns an empty string, the search returns nothing, and the cards render empty with a bias score of 0.00.

Get keys from [OpenRouter](https://openrouter.ai/keys) and [SerpApi](https://serpapi.com/manage-api-key).

### Configuration

| Variable | Used for | Notes |
|---|---|---|
| `OPENROUTER_API_KEY` | Bias score, summaries, explanations | Free-tier model (`google/gemma-3n-e2b-it:free`) |
| `SERPAPI_API_KEY` | Google News search | Free tier has a monthly search cap |

Both are read from the environment — **never commit them.** If you fork this, rotate anything that has ever been in a commit; removing a key from the latest version does not remove it from history.

## How it's put together

`analyze_from_input` is the whole pipeline. It makes **five** model calls per run:

| Call | Purpose | Token cap |
|---|---|---|
| Bias classifier | Content → one number, −1.0 … +1.0 | 50 |
| Right summary | Content → exactly 3 bullets, right-wing framing | 220 |
| Left summary | Content → exactly 3 bullets, left-wing framing | 220 |
| Right "why" | One paragraph, max ~120 words | 300 |
| Left "why" | One paragraph, max ~120 words | 300 |

(A topic search adds one more, 80 tokens, to turn your phrase into a news query.)

| Function | Job |
|---|---|
| `get_response` | One chat completion against OpenRouter, temperature 0.3 |
| `serpapi_search_news` | Google News query → title / link / source tuples |
| `fetch_article` | Fetch a URL, strip scripts and nav, return readable paragraphs |
| `combine_texts_from_urls` | Merge several sources into one bounded text block |
| `safe_extract_float` | Pull the bias number out of the reply; default 0.0 if it rambles |
| `render_results` | The bias bar, the two summary cards, the source list |

Everything is synchronous and single-user. There is no database, no session, no stored history — close the tab and it's gone.

## Limits worth knowing

- **The bias score is model judgement, not measurement.** It's one classifier call over the first ~3,000 characters. It can be confidently wrong, and it says nothing about whether the reporting is accurate.
- **Summaries are generated, not retrieved.** They characterise two framings; they can flatten nuance or invent emphasis. The source list is the part you can check.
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
