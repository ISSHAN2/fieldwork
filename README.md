# Fieldwork

[Open the interactive preview](https://fieldwork-marketing-studio-dp5qbfi8r-isshan2s-projects.vercel.app/) · [ComfyUI setup](WORKFLOWS.md)

Explore a sample dashboard, compare public posts and turn research into a draft. The local studio stores work in SQLite.

[![Fieldwork sample dashboard with publishing activity and channel mix](screens/dashboard.jpg)](https://fieldwork-marketing-studio-dp5qbfi8r-isshan2s-projects.vercel.app/)

## Run locally

Requires Python 3.10+; no packages or API keys required for the basic studio.

```sh
python studio.py
```

Open http://127.0.0.1:8210. Create a caption draft without installing a model, import test research data, and review the underlying evidence. The initial brand profile is a fictional illustration, not a client account. Daily scheduling and initial feed fetching are disabled by default; collection is an explicit user action.

```sh
python -m unittest discover -s tests -v
python research.py --help
```

## Architecture

- Studio UI: vanilla JavaScript, HTML and CSS (studio-web/).
- HTTP server and local session protection: studio.py.
- Persistent research records, data validation and analytics: studio_data.py.
- Asynchronous jobs and reviewable drafts: studio_jobs.py.
- CLI researcher, discovery, evidence selection and decision workflows: research.py, discovery.py, intelligence.py, decision.py.

Optional local inference and image/video rendering require existing model software and compatible workflow dependencies. The repository includes the sanitized [image](graphs/image.json) and [video](graphs/video.json) API graphs, and the local adapters now use them by default. See [ComfyUI setup and requirements](WORKFLOWS.md). GPU execution has not been verified in this public export. No private runs, generated media or personal databases are included.

The studio is a single-user localhost prototype, not a secure public web service or automated publishing tool. Do not bind it to a public network. Public data retrieval is subject to source availability and terms. Research inferences require human review.

The archive’s example data, historical reports, personal paths and media were excluded from this public export.

## Hosted workspace

Start from an empty setup screen. Enter a website or supported public profile, choose a goal and optionally enter a competitor URL. Fieldwork opens the organization's dashboard and prepares a review draft if a source is available and automatic preparation is enabled. The optional ExampleInvoice workspace is fictional. Research, drafts and plans stay in this browser. Export a snapshot before clearing browser storage.

- Use the reporting period, chart, network list and searchable source rows to investigate activity. Compare posts uses a median with at least three comparable observations. Missing counts have no implied value.
- Medium uses public RSS. Hacker News links represent sampled discussion across a domain, including third-party authors. Neither supplies private author statistics.
- Open Daily workflow to choose preparation days and a preferred delivery time. Preparation runs on opening the app. A planned date alone does not send anything.
- Under Social accounts, link profiles through [Buffer](https://publish.buffer.com/), enter a personal API key for this session, choose a Buffer organization and connect its channels. Use Channel performance for recent sent posts. Verify permissions for your channels. Use a trusted deployment only. The key goes through the deployment to Buffer on each request and is held in tab memory until disconnect or reload.
- In Content studio, create a post or open an existing draft, preview it, mark it ready, select a supported channel, choose a time or immediate delivery and confirm. Check the returned Buffer status. Use Buffer to verify delivery, change or cancel a scheduled post and resolve ambiguous failures before retrying. Fieldwork keeps the initial receipt. It does not poll for later status changes.

The hosted edition needs a Vercel project rooted here with the Node dependencies in package.json, Python build command and the API functions. Running python build_demo.py alone produces the static shell and sample fixtures. The local Python studio is separate. ComfyUI requires a running installation, matching workflows, models and nodes. The website cannot render on a visitor’s GPU by itself.

See [research and design](RESEARCH-AND-DESIGN.md) and [workflows](WORKFLOWS.md).

### Source coverage and refresh

A company URL starts first-party page, RSS, Atom, blog and linked-profile discovery. YouTube, Bluesky and mastodon.social can provide public activity when available. Link-only profiles are listed separately. Use Manage tracking to attach additional feeds or a post export. Competitor suggestions require a public company record with a matching website and a shared product or industry. Confirm the fit yourself or track another website. Website lookups disclose the public domain to public search and knowledge services. Coverage is bounded. First-party sites and third-party services can decline requests.

The browser checks for stale sources every minute and on return, with a six-hour refresh interval. Close the tab and checks pause. Source counts reflect retrieved records, and a post with a date alone does not inform time of day. The tracker compares views or interactions by brand, platform, short-form flag and age group. It requires at least three other measured posts. Discussion links are reported separately. Suggestions are deterministic and grounded in titles, categories and observed metrics. They do not estimate search volume or guarantee reach.

### Creating posts

Create a post from a source or your own text. Attach JPEG, PNG, WebP, MOV, MP4 or WebM up to 40 MB, or turn the first line into a title graphic or five-second video. Video creation depends on browser support for MediaRecorder. Download captions and media individually. Attachments use IndexedDB and are excluded from JSON exports. To publish media, your Buffer key needs assets:write alongside normal posting permissions. Delivery sends the attachment in chunks after confirmation. Buffer and each network can enforce additional format requirements. Channel performance lets you add dated sent posts with external links to the dashboard. Refreshing provider data needs a current connection.

