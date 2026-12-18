# Fieldwork: product benchmark and redesign
## Scope
Fieldwork supports a local production studio and a hosted research and editorial workspace. Earlier benchmark notes below describe the stages leading to the current version.

## How the five dashboard references shaped Fieldwork

| Reference | What helps | Application |
| --- | --- | --- |
| Finexy | Compact related totals, searchable recent activity, secondary actions within reach | Four measures with coverage, searchable source ledger, direct draft and thread actions. |
| Journal | Day-by-day visibility, recent entries, prompts derived from history | The seven-day dashboard and fourteen-day planner distinguish plans and Buffer receipts. Opening a day shows drafts or starts a dated one. Topic buttons filter the underlying sources. |
| Consultation analytics | Metrics with denominators, color keyed categories, conversion stages | Measured post counts, clickable channel shares and review counts. Queue progress shows approved drafts over active drafts. A conversion percentage needs actual conversion events. |
| Salesify | Clear navigation, selectable period, volume versus trend | A collapsed or expanded sidebar, period selector, stacked activity bars and a line view of available metrics by publication date. |
| Firma | Organization context, contextual actions, chart inspection and task list | Workspace switcher, persistent URL search, source export, keyboard-accessible period columns, review queue and upcoming dates. |

A company with no dated social sample gets the website findings in the graph space. Fieldwork never assigns synthetic company engagement. Activity is a snapshot of fetched and imported sources. The line chart sums reported values for posts grouped by publication time. It cannot reconstruct historical follower growth. Medium articles and Hacker News submissions remain separate sources. Hacker News search is limited to the latest 30 matching stories within a year, including subdomains. Private analytics require account access or data provided by the operator.

The approval step and the delivery step are separate. The [Buffer API](https://developers.buffer.com/) handles delivery after confirmation. [Post status](https://developers.buffer.com/types/PostStatus.html) and [metric fields](https://developers.buffer.com/types/PostMetric.html) determine what Fieldwork can report. Provider tests mock the external requests, so they do not prove account permissions or live delivery. See the README for connection steps.

## Earlier research


## Benchmark, method and decisions
- Hands-on: [Buffer guest workspace](https://publish.buffer.com/p). Opened the calendar, launched the composer, chose LinkedIn, entered fictional text and saw a channel preview; cleared it without saving or publishing. Opened Insights and enabled preview. Calendar is a planning surface independent of whether a post is published; editor retains context; unconnected accounts are explicit. Implemented editable planned date/channel and a week view, a distinct review preview, and clearly marked public demo.
- [Buffer ideas](https://support.buffer.com/articles/creating-ideas-in-buffer-7gu7n0Hyyq): separate inspiration from content output. Implemented evidence-linked editorial candidates as an entry point, rather than a blank prompt.
- [Semrush Social Tracker](https://www.semrush.com/knowledge-base/en/articles/18178585-social-tracker): selected window, competitors, per-network posts, metrics and top content. Implemented comparison table, source coverage denominators, searchable evidence and metric sorting. We cannot infer audience growth or full channel history from snapshots.
- [Sprout Social competitive query workflow](https://support.sproutsocial.com/hc/en-us/articles/360044731451-Competitive-Analysis-Topic-Template): explicit competitors and query terms. Implemented configured business-term coverage instead of assuming every business is an invoicing product. Existing website/feed setup remains.
- [Later visual planner](https://later.com/social-media-content-calendar/): calendar and asset linkage. Implemented week view and draft-to-media connection; no automated scheduling claims.
- [Jasper Brand Voice](https://www.jasper.ai/blog/introducing-brand-voice): business facts and tone as generation inputs. Retained the validated brand brief and claim allowlist; keep draft evidence instead of discarding it when a topic is supplied.
- [Brandwatch](https://www.brandwatch.com/demo/platform/): consumer research is a separate capability; demo requires contact details, so only public product information was reviewed. Do not label brand-post questions consumer demand.
- [ComfyUI workflow templates](https://github.com/Comfy-Org/docs/blob/main/interface/features/template.mdx): explicit missing model/node requirements. Exposed setup guide and API graphs in the asset library and defaulted adapters to recovered graphs. GPU compatibility remains untested.
- [Pulse Metrics, Behance](https://www.behance.net/gallery/251128195/Pulse-Metrics-Marketing-Analytics-Dashboard): hierarchy between decisions and detailed reports. Implemented prioritized briefing before raw tables.
- [SocialSync, Behance](https://www.behance.net/gallery/219642011/SocialSync-Social-Media-Management-UIUX): visual review of its dashboard screenshot, grouped metrics, contextual panels; use whitespace and intentional data density, reject ornamental charts.
- [Opedia, Behance](https://www.behance.net/gallery/239878167/Marketing-Campaign-Analytics-SaaS-UX-UI-Design): overview versus granular reporting, relevant metric grouping. Retained detailed analysis as tabs and added coverage.
- [Social Orbit, Behance](https://www.behance.net/gallery/217208519/Social-Orbit-Social-Media-Management-UXUI), [responsive analytics case study, Behance](https://www.behance.net/gallery/176757627/Social-Media-Analytics-Dashboard-Case-Study): compared responsive dashboard structures as concept references, not verified product behavior.
- [Contiyo calendar, Dribbble](https://dribbble.com/shots/24325348-Contiyo-Calendar): inspected screenshot with calendar, contextual detailed panel and platform distinctions. Implemented seven-day plan with quick date-specific draft entry.
- [Keitoto calendar, Dribbble](https://dribbble.com/shots/27296011-Social-Media-Analytics-Dashboard-Content-Scheduling-Timezone): explicit scheduling/filter/status vocabulary. Fieldwork labels plans rather than scheduled publishing.

## Design rationale
Start with “what should I investigate next?” Give the analyst an evidence-backed topic, the number and identity of brands supporting it, a source link, and a concrete action. Rank by distinct brands and repeated title observations (not by estimated market demand). The evidence library carries a selected post ID to the backend, retaining real URL and user-edited topic. The draft keeps its review status, channel and optional planned date in persistent storage; calendar is a view over these values. Use clear, warm paper and restrained green accents, serif editorial heading and original evidence-to-creation diagram, modest transitions and reduced-motion support. Data visualization displays actual sample counts and measurement completeness; no fake sentiment score, inferred ROI, fabricated trend or false publishing status.

## Verification and limits
Automated tests cover source validation, selected-post lineage, planned dates/channel, duplicate question aggregation, arbitrary business keyword scope, existing collection and deterministic generation. Public sample uses 36 explicitly fictional observations across three brands and channels; actual live research requires configured sources. Exact title grouping is lexical, not semantic analysis; no automatic search-volume or consumer sentiment inference. Paid tools were reviewed using public documentation and screenshots, not authenticated accounts. No user survey or observed UX study was performed.

## Starting with a company

The previous workspace required people to supply a dataset before they could assess a competitor. The hosted version now accepts a domain or supported social URL. It reads up to three public HTML pages, including a pricing link where available. It checks one linked Bluesky or mastodon.social feed and keeps the page sources alongside the public post sample. There is no model call. Counts of shared words describe vocabulary, not audience intent.

### Product decisions from published examples

- [Metricool](https://help.metricool.com/how-to-add-competitors-in-metricool-sgjjg) starts competitor tracking with account identification. Try research before creating an organization. Company pages supply possible accounts, so manual handle entry is optional.
- [Rival IQ](https://help.rivaliq.com/en/articles/2043703-analyzing-your-performance-using-social-posts) surfaces engaging posts and hashtags. Give replies, reposts and likes independent sort controls. Link every result back to its post.
- [Socialinsider](https://www.socialinsider.io/blog/competitive-intelligence-report/) compares content pillars. Our narrower implementation shows repeated words and their underlying posts. A repeated word alone does not establish a theme.
- [Brand24](https://help.brand24.com/en/articles/9159632-sources-filter) separates mention sources. Keep company claims and observed post activity in separate sections.
- [vidIQ](https://vidiq.com/features/outliers/) compares videos against a channel baseline. Compare the top post with the median of the other measured posts, requiring at least three peers. The sample can mix post ages.
- [BuzzSumo](https://help.buzzsumo.com/en/articles/1633304-what-is-an-evergreen-score) and [Fanpage Karma](https://www.fanpagekarma.com/insights/your-guide-to-instagram-competitor-analysis/) illustrate questions about long-term relevance and posting time. A single snapshot cannot establish either. Defer those recommendations.

### Scope and checks

The hosted /api/research function requires the Node dependencies in package.json. A static copy of demo or the Python studio alone cannot provide this endpoint. Public lookups send the submitted URL to the deployment. Do not paste confidential links. Recent reports are stored on this browser per workspace. Client-side reports and manually imported benchmark data remain separate. To test, enter buffer.com, inspect the source pages, check any public feed found, select a shared term and open a source-linked draft. External sites and counts change over time.
