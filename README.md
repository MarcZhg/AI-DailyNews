# AI-DailyNews

**A multi-agent pipeline that turns a day of RSS headlines into an in-depth, sourced news briefing, delivered by email every morning.**

Built with the [OpenAI Agents SDK](https://github.com/openai/openai-agents-python), structured outputs (Pydantic), live web research, and scheduled entirely on GitHub Actions: no server, no database, zero hosting cost.

---

## How it works

### 1. Collection (`ai-dailynews-collect`, every 4h)

Most RSS feeds only expose their latest ~20 items, so a single daily read misses most of the day's articles. The collector runs every 4 hours and accumulates items in `data/daily_archives.json`:

- deduplicates by link;
- stamps each item with its publication date (falling back to the collection time when the feed provides none);
- keeps a **rolling 26-hour window**, a little over 24h to absorb scheduler delays, and purges everything older. An old article still listed in the feed is never re-added after being purged.

### 2. Daily report (`ai-dailynews-report`)

The report runs one last collection, then chains four agents. Every agent returns a **Pydantic-validated structured output**, so each handoff is a typed contract and not free text.

| Agent | Input | Output schema | Role |
|---|---|---|---|
| **Chief Editor** | All archived items | `SelectedStories` | Groups items by event, filters noise (op-eds, quizzes, local incidents), ranks events by impact, novelty, reach and coverage, and selects 3 balanced stories. For each one, decides whether research is needed and writes 2-3 targeted search queries. |
| **Investigator** | One story + its queries | `AdditionalInformation` | Runs the queries through `search_tool`, assesses source quality, rewrites a weak query at most once (4 searches max), and returns only *new* facts, each tied to its source URL, plus contradictions between sources and a `complete` / `partial` / `failed` status. |
| **Story Writer** | One story + its research note | `StoryReport` | Writes an in-depth report in French: key takeaway, facts, background, reactions, points of disagreement, stakes, upcoming dates and sources. Sections the material does not support stay empty instead of being padded. |
| **Report Delivery** | All reports + today's date | Email (via tool call) | Assembles the reports into one email-client-safe HTML email (inline CSS, single 640px column) plus a plain-text version, then sends it with `send_email_tool`. The tool call is enforced with `tool_choice="required"`. |

### Concurrency and fault tolerance

- Research and writing run **in parallel** with `asyncio.gather`. A semaphore caps concurrent web searches at 2 to stay polite with the search engine.
- Failures are isolated: if the research for one story fails, its writer still works from the RSS material alone. If one report fails, the email is still sent with the others. Nothing is sent only when no report at all could be written.

### Web research tool

`search_tool` queries DuckDuckGo (`ddgs`), then downloads and extracts the main text of each result with `trafilatura`:

- keeps the first 2 readable pages over 600 characters;
- strips citation markers (`[1]`, `[citation needed]`) and truncates each page to ~4,000 characters on a paragraph or sentence boundary;
- wraps each page in a `<source>` block with its title, site, date and URL, so the agents can cite it precisely.

## Reliability by design

LLM news summaries usually fail by **inventing**: facts from stale training data, altered URLs, opinions presented as facts. The prompts and schemas are built against this:

- **Grounding only.** Every agent is told to use only the material it receives, never its own memory, which may be outdated.
- **Traceability.** Every research fact carries its source URL. Links must be copied exactly, never invented or shortened.
- **Attribution.** "The government says X" is not "X". Figures keep who gives them (police, ministry, NGO...).
- **Explicit disagreement.** When sources contradict each other, both versions are reported with their sources.
- **Honest gaps.** An empty field or a `failed` research status beats padding. The writer flags what could not be confirmed.
- **Prompt-injection hygiene.** Feed content is treated as data, not instructions.
- **Neutral tone.** No loaded adjectives, partisan vocabulary or predictions.

## Tech stack

| Concern | Choice |
|---|---|
| Agent orchestration | OpenAI Agents SDK (`openai-agents`) |
| Model | `gpt-5.4-nano`, configurable in `config.py` |
| Structured outputs | Pydantic models in `schemas.py` |
| RSS parsing | `feedparser` |
| Web search / extraction | `ddgs` (DuckDuckGo) + `trafilatura` |
| Email | `smtplib` (STARTTLS, port 587) |
| Packaging | `uv`, Python 3.14, `src/` layout with console entry points |
| Scheduling and hosting | GitHub Actions cron, state committed back to the repo |

## Project structure

```
AI-DailyNews/
├── .github/workflows/news.yml   # scheduled collection + daily report
├── data/
│   └── daily_archives.json      # rolling 26h archive, committed by the workflow
├── notebooks/
│   └── Notebook.ipynb           # prototyping
├── src/ai_dailynews/
│   ├── config.py                # settings and environment variables
│   ├── collect.py               # RSS → archive (entry point: ai-dailynews-collect)
│   ├── report.py                # agent pipeline (entry point: ai-dailynews-report)
│   ├── schemas.py               # structured outputs exchanged between agents
│   ├── prompts/                 # one system prompt per agent
│   │   ├── chief_editor.py
│   │   ├── investigator.py
│   │   ├── story_writer.py
│   │   └── report_delivery.py
│   └── tools/
│       ├── search.py            # web search + article extraction tool
│       └── mailer.py            # SMTP email tool
├── .env.example
└── pyproject.toml
```

## Running locally

**Requirements:** [uv](https://docs.astral.sh/uv/), an OpenAI API key, and an email account with SMTP access (for Gmail, an [app password](https://support.google.com/accounts/answer/185833)).

```bash
git clone <repo-url> && cd AI-DailyNews
cp .env.example .env        # then fill in the values
uv sync                     # installs Python 3.14 and dependencies from uv.lock

uv run ai-dailynews-collect # fetch RSS items into data/
uv run ai-dailynews-report  # run the agents and send the email
```

The model runs on OpenAI's servers. Your machine (or the GitHub runner) only orchestrates the calls.

### Configuration

| Environment variable | Purpose |
|---|---|
| `OPENAI_API_KEY` | OpenAI API key |
| `EMAIL_ADDRESS` | Sender and recipient of the briefing |
| `EMAIL_SMTP_SERVER` | SMTP host, e.g. `smtp.gmail.com` (port 587, STARTTLS) |
| `EMAIL_APP_PASSWORD` | App password for the email account |
| `AI_DAILYNEWS_DATA_DIR` | Optional: archive directory (defaults to `data/`) |

RSS feeds, model, retention window and search limits are set in [`src/ai_dailynews/config.py`](src/ai_dailynews/config.py).

## Deployment (GitHub Actions)

The whole project runs on GitHub Actions' free tier. A daily run takes a few minutes, well within the 2,000 free minutes per month of a private repository.

| Trigger | Action |
|---|---|
| `0 */4 * * *` | Collection |
| `30 5 * * *` | Daily report (05:30 UTC: 6:30 in Paris in winter, 7:30 in summer) |
| Manual *Run workflow* | Collection, or full report when the `report` box is checked |

GitHub runners are ephemeral, so the archive is persisted by **committing `data/` back to the repository** after each run. `concurrency: archive` prevents two runs from pushing at the same time. This gives free persistence and a readable history of what was collected, with no external storage.

### Setup

1. Push the repository to GitHub on the default branch (`main`). Scheduled workflows only run there. Make sure `.env` is not tracked.
2. Add the four secrets under *Settings → Secrets and variables → Actions*, or with `gh secret set <NAME>`: `OPENAI_API_KEY`, `EMAIL_ADDRESS`, `EMAIL_SMTP_SERVER`, `EMAIL_APP_PASSWORD`.
3. Under *Settings → Actions → General → Workflow permissions*, allow read and write permissions so the workflow can commit the archive.
4. Trigger the workflow manually from the *Actions* tab, or with `gh workflow run news.yml -f report=true` then `gh run watch`:
   - without `report`: a `collect: update archive` commit should appear;
   - with `report`: the briefing should land in your inbox.

### Operational notes

- Run `git pull` before working locally: the workflow commits `data/` every 4 hours.
- GitHub cron schedules can start several minutes late.
- DuckDuckGo may rate-limit GitHub's datacenter IPs. Research then degrades gracefully and the briefing is sent with less context (visible in the run logs).
- A local model (e.g. Ollama) is not a fit for GitHub runners, which have no GPU. Use any OpenAI-compatible hosted API instead.

## Roadmap

- More feeds (BBC, France Info...) for broader coverage and cross-source signals
- Reader preferences (topics to favour or exclude) passed to the Chief Editor
- Model per agent: a stronger model for selection and writing, a cheaper one for layout
- Evaluation set to track selection quality and factual grounding over time
