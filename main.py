import os

from nicegui import ui, run
import requests
from bs4 import BeautifulSoup
import re
from urllib.parse import urlparse, quote_plus

# Keys come from the environment so they never live in the repo:
#   export OPENROUTER_API_KEY="sk-or-v1-..."
#   export SERPAPI_API_KEY="..."
OPENROUTER_KEY_PLACEHOLDER = "sk-or-v1-REPLACE_WITH_YOUR_OPENROUTER_KEY"
SERPAPI_KEY_PLACEHOLDER = "REPLACE_WITH_YOUR_SERPAPI_KEY"
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", OPENROUTER_KEY_PLACEHOLDER)
SERPAPI_API_KEY = os.environ.get("SERPAPI_API_KEY", SERPAPI_KEY_PLACEHOLDER)
OPENROUTER_MODEL = "google/gemma-3n-e2b-it:free"
LOADING_TEXT = "Gathering sources and analyzing"


def get_response(prompt, model=OPENROUTER_MODEL, max_tokens=600):
    if not OPENROUTER_API_KEY or OPENROUTER_API_KEY == OPENROUTER_KEY_PLACEHOLDER:
        return ""
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions",
                             headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}",
                                      "Content-Type": "application/json", },
                             json={"model": model, "messages": [{"role": "user", "content": prompt}],
                                   "max_tokens": max_tokens, "temperature": 0.3, }, timeout=30, )
        data = resp.json()
        if "choices" in data and len(data["choices"]) > 0:
            msg = data["choices"][0].get("message", {}) or {}
            return msg.get("content", "") or ""
        print(f"API response error: {data}")
        return ""
    except Exception as e:
        print(f"API call error: {e}")
        return ""


def serpapi_search_news(query, num_results=5):
    if not SERPAPI_API_KEY or SERPAPI_API_KEY == SERPAPI_KEY_PLACEHOLDER:
        return []
    params = {
        "engine": "google",
        "q": query,
        "tbm": "nws",
        "num": num_results,
        "api_key": SERPAPI_API_KEY,
    }
    url = "https://serpapi.com/search.json?" + "&".join(f"{k}={quote_plus(str(v))}" for k, v in params.items())
    r = requests.get(url, timeout=12)
    r.raise_for_status()
    data = r.json()
    results = []
    if "news_results" in data and isinstance(data["news_results"], list):
        for item in data["news_results"][:num_results]:
            results.append({"title": item.get("title") or item.get("snippet") or "",
                            "link": item.get("link") or item.get("source") or "", "source": item.get("source") or "", })
    elif "organic_results" in data and isinstance(data["organic_results"], list):
        for item in data["organic_results"][:num_results]:
            results.append({"title": item.get("title") or "", "link": item.get("link") or item.get("link") or "",
                            "source": item.get("source") or "", })
    return results


def fetch_article(url, max_paragraphs=20):
    try:
        r = requests.get(url, timeout=10,
                         headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"})
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        title_tag = soup.find("h1")
        title = title_tag.get_text(strip=True) if title_tag else (
            soup.title.get_text(strip=True) if soup.title else "No title found")
        paragraphs = [p.get_text(strip=True) for p in soup.find_all("p") if p.get_text(strip=True)]
        if paragraphs:
            short = " ".join(paragraphs[:max_paragraphs])
        else:
            short = soup.get_text(separator=" ", strip=True)[:3000]
        return title, short
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return "", ""


def combine_texts_from_urls(urls, per_url_paragraphs=12, max_total_chars=20000):
    combined = []
    sources = []
    for u in urls:
        t, txt = fetch_article(u, max_paragraphs=per_url_paragraphs)
        if txt:
            combined.append(txt)
            sources.append({"title": t, "link": u})
        if sum(len(x) for x in combined) >= max_total_chars:
            break
    combined_text = "\n\n".join(combined)
    if len(combined_text) > max_total_chars:
        combined_text = combined_text[:max_total_chars]
    return combined_text, sources


def safe_extract_float(text, default=0.0):
    found = re.findall(r'-?\d+\.?\d*', text)
    if not found:
        return default
    val = float(found[0])
    return max(-1.0, min(1.0, val))


def simple_summarize(text, leaning="right"):
    if not text:
        return ["- No text available to summarize."]
    sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 30]
    if not sentences:
        return [f"- {text[:200]}..."]
    sentences.sort(key=len, reverse=True)
    chosen = sentences[:3]
    if leaning == "right":
        prefixes = ["(Right-leaning) ", "", ""]
    else:
        prefixes = ["(Left-leaning) ", "", ""]
    bullets = [f"- {prefixes[i]}{chosen[i].strip()}" for i in range(len(chosen))]
    return bullets


def looks_like_need_text(resp):
    if not resp:
        return True
    lowered = resp.lower()
    triggers = ["please provide", "need the text", "provide the text", "i need the text", "paste the"]
    return any(t in lowered for t in triggers)


def ai_echoes_text(ai_resp, source_text, check_chunk=50, max_checks=10):
    if not ai_resp or not source_text:
        return False
    if len(ai_resp) > 2000:
        return True
    step = max(1, (len(source_text) // max_checks))
    for i in range(0, len(source_text) - check_chunk, step):
        chunk = source_text[i:i + check_chunk].strip()
        if chunk and chunk in ai_resp:
            return True
    return False


def generate_search_query_from_topic(topic):
    if not topic:
        return ""
    prompt = "Given this topic or article title, produce a concise Google News search query (2-6 words) ""that would find multiple news sources covering the topic. Output ONLY the query text, no explanation.\n\n"f"Topic/title: {topic}"
    resp = get_response(prompt, max_tokens=80)
    if not resp:
        return (topic.split("|")[0][:100]).strip()
    return resp.strip().strip('"').strip("'")


def analyze_from_input(user_input, max_news_results=6):
    is_url = bool(re.match(r'^https?://', user_input.strip()))
    initial_title = ""
    initial_content = ""
    if is_url:
        initial_title, initial_content = fetch_article(user_input.strip(), max_paragraphs=20)
        seed_for_query = initial_title or initial_content[:150] or user_input.strip()
    else:
        seed_for_query = user_input.strip()

    query = generate_search_query_from_topic(seed_for_query)

    search_results = serpapi_search_news(query, num_results=max_news_results)
    urls = [r.get("link") for r in search_results if r.get("link")]
    if not urls and is_url:
        urls = [user_input.strip()]

    combined_text, sources = combine_texts_from_urls(urls, per_url_paragraphs=12, max_total_chars=18000)
    if not combined_text and initial_content:
        combined_text = initial_content
        sources = [{"title": initial_title, "link": user_input.strip()}]

    if not combined_text:
        return {"bias": 0.0, "query": query, "sources": [], "Right Summary": "- Unable to fetch content from sources",
                "Left Summary": "- Unable to fetch content from sources",
                "Right Why": "Unable to analyze - no content available",
                "Left Why": "Unable to analyze - no content available", "title": seed_for_query[:120], }

    bias_prompt = (
                "You are a political bias classifier. Analyze the news content below and classify its political bias.\n\nOutput ONLY a number between -1.0 and 1.0:\n- Use -1.0 to -0.5 for left-leaning content\n- Use -0.5 to 0.5 for centrist/balanced content\n- Use 0.5 to 1.0 for right-leaning content\n\nOutput format: Just the number, nothing else (example: -0.3 or 0.7)\n\nContent:\n" + combined_text[
            :3000])
    bias_response = get_response(bias_prompt, max_tokens=50)
    print(f"Bias AI response: '{bias_response}'")
    bias_value = safe_extract_float(bias_response, default=0.0)
    print(f"Extracted bias value: {bias_value}")
    snippet_for_summaries = combined_text[:4000]
    right_prompt = (
                "Summarize the following combined news content into EXACTLY 3 concise bullet points (each on its own line, start each line with '-') FROM A RIGHT-WING PERSPECTIVE. Do NOT repeat verbatim lines from the content; use your own words and output ONLY the 3 bullets.\n\n" + snippet_for_summaries)
    left_prompt = (
                "Summarize the following combined news content into EXACTLY 3 concise bullet points (each on its own line, start each line with '-') FROM A LEFT-WING PERSPECTIVE. Do NOT repeat verbatim lines from the content; use your own words and output ONLY the 3 bullets.\n\n" + snippet_for_summaries)
    right_ai = get_response(right_prompt, max_tokens=220)
    left_ai = get_response(left_prompt, max_tokens=220)
    right_why = (
                "Explain why someone might have a right-leaning view on this issue. Write one clear paragraph in your own words (max 120 words). Output ONLY the paragraph.\n\n" + snippet_for_summaries[
            :2000])
    left_why = (
                "Explain why someone might have a left-leaning view on this issue. Write one clear paragraph in your own words (max 120 words). Output ONLY the paragraph.\n\n" + snippet_for_summaries[
            :2000])
    import time
    time.sleep(1)
    right_why_ai = get_response(right_why, max_tokens=300)
    time.sleep(1)
    left_why_ai = get_response(left_why, max_tokens=300)
    if looks_like_need_text(right_ai) or ai_echoes_text(right_ai, snippet_for_summaries):
        right_text = "\n".join(simple_summarize(snippet_for_summaries, leaning="right"))
    else:
        lines = [l.strip() for l in right_ai.splitlines() if l.strip()]
        bullets = [l for l in lines if l.startswith("-")]
        if not bullets:
            bullets = lines[:3]
            bullets = [("- " + b).strip() for b in bullets]
        right_text = "\n".join(bullets[:3]) if bullets else "\n".join(
            simple_summarize(snippet_for_summaries, leaning="right"))

    if looks_like_need_text(left_ai) or ai_echoes_text(left_ai, snippet_for_summaries):
        left_text = "\n".join(simple_summarize(snippet_for_summaries, leaning="left"))
    else:
        lines = [l.strip() for l in left_ai.splitlines() if l.strip()]
        bullets = [l for l in lines if l.startswith("-")]
        if not bullets:
            bullets = lines[:3]
            bullets = [("- " + b).strip() for b in bullets]
        left_text = "\n".join(bullets[:3]) if bullets else "\n".join(
            simple_summarize(snippet_for_summaries, leaning="left"))

    if not right_why_ai or looks_like_need_text(right_why_ai):
        right_why_ai = "Right-leaning individuals might view this issue through the lens of individual liberty, limited government intervention, and traditional values."
    if not left_why_ai or looks_like_need_text(left_why_ai):
        left_why_ai = "Left-leaning individuals might view this issue through the lens of social equity, collective welfare, and systemic change."

    source_links = [s.get("link") for s in sources][:8]
    if is_url and user_input.strip() not in source_links:
        source_links.insert(0, user_input.strip())

    return {"bias": bias_value, "query": query, "sources": source_links, "Right Summary": right_text,
            "Left Summary": left_text, "Right Why": right_why_ai, "Left Why": left_why_ai,
            "title": initial_title if initial_title else (
                        seed_for_query[:120] + ("..." if len(seed_for_query) > 120 else "")), }


ui.add_head_html('''
<style>
  body { background: #0b0b0c; color: #e6e6e6; font-family: Inter, system-ui, sans-serif; }
  .main { max-width: 900px; margin: 32px auto; padding: 18px; }
  .card { background: rgba(18,18,18,0.85); border-radius: 10px; padding: 18px; margin-bottom: 14px; border: 1px solid rgba(255,255,255,0.04); }
  .bias-bar { width: 100%; height: 36px; background: linear-gradient(90deg, #3b82f6 0%, #9ca3af 50%, #ef4444 100%); border-radius: 20px; position: relative; margin-top: 12px; }
  .bias-dot { position: absolute; width: 20px; height: 20px; background: white; border-radius: 50%; top: 8px; left: 0; transform: translateX(-50%); box-shadow: 0 2px 8px rgba(0,0,0,0.5); }
</style>''')
with ui.column().classes('main'):
    ui.label("News Analyzer (combined sources)").style('font-size:28px; font-weight:700; margin-bottom:6px')
    ui.label(
        "Paste an article URL or a topic. The assistant will generate a Google News query, fetch multiple sources, combine them, and summarize left & right.").style(
        'color: #bdbdbd; margin-bottom:12px')
    with ui.card().classes('card'):
        link_input = ui.input(label='Article URL or Topic',
                              placeholder='https://example.com/news-article  OR  e.g. "inflation and fed policy"').style(
            'width:100%')
        analyze_btn = ui.button("Analyze (search & summarize)").props('unelevated').style('margin-top:10px')
    results_container = ui.column().style('width:100%')


def show_loading_dialog():
    d = ui.dialog()
    with d:
        ui.card().classes('card')
        ui.label(LOADING_TEXT)
    d.open()
    return d


def clamp_position_pct(pct):
    return max(1, min(99, pct))


def render_results(results):
    results_container.clear()
    with results_container:
        ui.label(results.get("title", "Article/Topic")).style('font-size:18px; font-weight:700; margin-top:8px')
        with ui.card().classes('card'):
            ui.label("Article Bias").style('color:#a855f7; font-weight:600')
            bias_value = results.get("bias", 0.0)
            position = ((bias_value + 1) / 2) * 100
            position = clamp_position_pct(position)

            ui.html(f'''
                <div style="width:100%;">
                  <div class="bias-bar">
                    <div class="bias-dot" style="left:{position}%;"></div>
                  </div>
                  <div style="display:flex; justify-content:space-between; margin-top:8px;">
                    <span style="color:#3b82f6; font-weight:600;">Left</span>
                    <span style="color:#9ca3af; font-weight:600;">Center</span>
                    <span style="color:#ef4444; font-weight:600;">Right</span>
                  </div>
                  <div style="margin-top:8px; color: #d1d5db;">Bias Score: {bias_value:.2f}</div>
                </div>
            ''', sanitize=False)
        right = results.get("Right Summary", "")
        left = results.get("Left Summary", "")
        right_why = results.get("Right Why", "")
        left_why = results.get("Left Why", "")
        with ui.row():
            with ui.card().classes('card').style('flex:1; margin-left:8px'):
                ui.label("Left Summary").style('color:#3b82f6; font-weight:600; margin-bottom:8px')
                ui.html(f"<pre style='white-space:pre-wrap; color:#e6e6e6'>{left}</pre>", sanitize=False)
                ui.label("Why This View").style('color:#3b82f6; font-weight:600; margin-top:16px; margin-bottom:8px')
                ui.html(f"<p style='color:#e6e6e6'>{left_why}</p>", sanitize=False)
            with ui.card().classes('card').style('flex:1; margin-right:8px'):
                ui.label("Right Summary").style('color:#ef4444; font-weight:600; margin-bottom:8px')
                ui.html(f"<pre style='white-space:pre-wrap; color:#e6e6e6'>{right}</pre>", sanitize=False)
                ui.label("Why This View").style('color:#ef4444; font-weight:600; margin-top:16px; margin-bottom:8px')
                ui.html(f"<p style='color:#e6e6e6'>{right_why}</p>", sanitize=False)
        with ui.card().classes('card'):
            ui.label("Sources (from SerpApi results)").style('color:#fbbf24; font-weight:600; margin-bottom:6px')
            for i, s in enumerate(results.get("sources", [])[:8], start=1):
                ui.link(f"{i}. {s}", s, new_tab=True).style('display:block; color:#e6e6e6; margin-bottom:6px')


def on_click_analyze(event=None):
    user_text = link_input.value.strip()
    if not user_text:
        ui.notify("Please enter a URL or topic", type='warning')
        return
    d = show_loading_dialog()
    results = analyze_from_input(user_text, max_news_results=6)
    d.close()
    render_results(results)


analyze_btn.on('click', on_click_analyze)
ui.run(title="News Analyzer (combined sources)", dark=True)