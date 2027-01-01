@api @search @pagination
Feature: Paginate article search by publication-date windows
  As a public-people person page
  I want date-windowed search results but don't need a total count
  So that  all pages load fast even for high-frequency names and shared links stay stable

  Scenario: First page of a high-frequency name loads without counting all matches
    Given many archived articles mention "Cyril Ramaphosa"
    When I request the first page with days=100 and no before cursor
    Then at most 100 distinct publication dates and at most 500 articles are returned
    And no COUNT over all matching articles is needed to build the response

  Scenario: Next page starts strictly before the oldest date shown
    Given a page whose oldest article date is 2026-12-01
    When I follow its next cursor before=2026-12-01
    Then all returned articles are published strictly before 2026-12-01 UTC
    And no article from 2026-12-01 appears on both pages

  Scenario: days counts distinct dates with matches and is capped at 100
    Given matching articles spread over 300 distinct publication dates
    When I request days=500
    Then the page is clamped to 100 days

  Scenario: The 500-article cap truncates to one less full day
    Given filling the newest days would exceed 500 articles partway through a day
    When I request the page
    Then that partial day is dropped entirely: up to 500 articles, whole days only, ending on a day boundary

  Scenario: The next cursor after truncation shows the truncated day
    Given a page truncated by the 500-article cap, the dropped day being 2026-10-05
    When I follow its next cursor before=<oldest date included in the page>
    Then the next page includes all articles from 2026-10-05 and nothing already shown

  Scenario: One day alone exceeds the article cap
    Given more than 500 matching articles share one UTC publication date
    When I request the page
    Then the request is rejected rather than splitting the day or exceeding the cap

  Scenario: The last page has no next cursor
    Given no matching articles exist strictly before the page's oldest date
    When I request the page
    Then the response has no next cursor, detected without counting matches

  Scenario: Date-window URLs are stable as new articles arrive
    Given a shared link with before and days parameters
    When newer matching articles are archived afterwards
    Then the link still returns the same date window
