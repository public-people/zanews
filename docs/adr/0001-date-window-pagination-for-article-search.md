# 1. Date-window pagination for article search

- Status: Implemented
- Date: 2027-01-01
- Related behaviour: `features/article_search_pagination.feature`
- Related: public-people-data `docs/adr/0001-date-window-pagination-for-person-news.md`

## Context

Person pages on public-people-data requested `limit=500&offset=0` for a name phrase
search. DRF `LimitOffsetPagination` runs `COUNT(*)` over all phrase matches and the
`LIMIT` query rechecks+sorts every matching row repo-wide (GIN bitmap heap scan;
rows are wide: body_html/body_text/tsvector). For high-frequency names (e.g. "Cyril
Ramaphosa") this exceeded gunicorn's default 30s timeout → zanews 502 → person page
500. Offset pages are also unstable: new scraped articles shift what "page 2" shows,
so shared links don't reproduce.

## Decision

Article search paginates by **publication-date windows**, not article offsets:

- Params: `before` (exclusive UTC date bound; absent = newest page) and `days`
  (number of **distinct dates containing matches**, default 100, **max 100**).
- A page returns the newest `days` distinct dates strictly before `before`, capped at
  **500 articles, filling whole days only**. If adding a day would exceed 500 articles,
  that day is dropped entirely (the page is truncated to one less full day) and `next`
  still points at `before=<oldest date included in the page>`, so the dropped day
  appears in full on the next page — pages always end on a day boundary and no day is
  ever split or skipped.
- **No `count`, no total pages.** Response carries `next` = `?before=<oldest date
  included in the page>&days=N`. The last page is detected with an early-stopping
  `EXISTS` probe for any match strictly before that cursor — not a count, and not
  "fewer than `days` dates returned", because the 500-article cap can truncate a page
  that still has older data.
- Implementation must keep the date range inside the index path so cost is
  proportional to the window, not the corpus: `published_at` btree range scan +
  per-row phrase filter, plus composite `USING GIN (published_at, full_text_search)`
  (`btree_gin` extension). The window (distinct dates) is computed in bounded chunks,
  starting at 31 days and doubling for each older chunk up to 366 days. Dense windows
  stop while chunks are small; sparse histories avoid dozens of small probes. Chunk
  sizes affect latency, not page contents or cursors. Never `COUNT(*)` over the
  phrase-filtered set.
- Legacy `limit`/`offset` may remain for other clients; person pages use
  `before`/`days`.

## Consequences

- No unbounded count query; only per-day counts inside adaptive bounded date chunks
  are aggregated.
- URLs are stable/shareable: archiving newer articles doesn't change a `before` window.
- Page size in articles varies (≤500); clients show only Older/Newest, no "Page X of Y".
  After a cap-truncated page, the Older link resumes at the truncated day.
- Dates are bucketed in UTC (`(published_at AT TIME ZONE 'UTC')::date`); `before` is
  exclusive, equal to the oldest date shown on the current page.
- One UTC day with more than 500 matches returns HTTP 400: returning it would either
  exceed the cap or split the day, and a date-only cursor cannot make progress without
  doing one of those.
