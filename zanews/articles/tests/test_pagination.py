import re
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import parse_qs, urlparse

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from zanews.articles.models import Article, Publication


UTC = timezone.utc


class DateWindowPaginationTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.publication = Publication.objects.create(
            name="Demo Daily", slug="demo-daily"
        )
        cls.url = reverse("article-list")

    def create_articles(self, day_counts, phrase="Cyril Ramaphosa", prefix="demo"):
        articles = []
        for day, count in day_counts.items():
            for index in range(count):
                published_at = datetime.combine(
                    day, time(8), tzinfo=UTC
                ) + timedelta(minutes=index)
                articles.append(
                    Article(
                        publication=self.publication,
                        title=f"{phrase} {prefix} {day} {index}",
                        body_html=f"<p>{phrase} demo article</p>",
                        body_text=f"{phrase} demo article",
                        published_at=published_at,
                        retrieved_at=published_at,
                        published_url=(
                            f"https://example.com/{prefix}/{day}/{index}"
                        ),
                        spider_name="demo",
                    )
                )
        Article.objects.bulk_create(articles)

    def get_window(self, phrase="Cyril Ramaphosa", **params):
        return self.client.get(
            self.url,
            {"basic_web_search": f'"{phrase}"', **params},
        )

    def test_days_are_clamped_and_last_page_has_no_next(self):
        start = date(2026, 1, 1)
        self.create_articles(
            {start + timedelta(days=offset): 1 for offset in range(105)}
        )

        response = self.get_window(days=500)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("count", response.data)
        self.assertEqual(len(response.data["results"]), 100)
        self.assertEqual(
            len(
                {
                    item["published_at"][:10]
                    for item in response.data["results"]
                }
            ),
            100,
        )
        next_query = parse_qs(urlparse(response.data["next"]).query)
        self.assertEqual(next_query["days"], ["100"])
        self.assertEqual(next_query["before"], ["2026-01-06"])
        self.assertEqual(
            next_query["basic_web_search"], ['"Cyril Ramaphosa"']
        )

        last_page = self.client.get(response.data["next"])
        self.assertEqual(last_page.status_code, status.HTTP_200_OK)
        self.assertEqual(len(last_page.data["results"]), 5)
        self.assertIsNone(last_page.data["next"])

    def test_article_cap_drops_a_day_and_next_page_resumes_it(self):
        self.create_articles(
            {
                date(2026, 3, 3): 300,
                date(2026, 3, 2): 300,
                date(2026, 3, 1): 1,
            }
        )

        first_page = self.get_window(days=100)

        self.assertEqual(first_page.status_code, status.HTTP_200_OK)
        self.assertEqual(len(first_page.data["results"]), 300)
        self.assertEqual(
            {item["published_at"][:10] for item in first_page.data["results"]},
            {"2026-03-03"},
        )
        next_query = parse_qs(urlparse(first_page.data["next"]).query)
        self.assertEqual(next_query["before"], ["2026-03-03"])

        second_page = self.client.get(first_page.data["next"])
        self.assertEqual(second_page.status_code, status.HTTP_200_OK)
        self.assertEqual(len(second_page.data["results"]), 301)
        self.assertEqual(
            sum(
                item["published_at"].startswith("2026-03-02")
                for item in second_page.data["results"]
            ),
            300,
        )
        self.assertFalse(
            any(
                item["published_at"].startswith("2026-03-03")
                for item in second_page.data["results"]
            )
        )
        self.assertIsNone(second_page.data["next"])

    def test_exact_article_cap_still_links_to_older_articles(self):
        self.create_articles(
            {
                date(2026, 4, 3): 250,
                date(2026, 4, 2): 250,
                date(2026, 4, 1): 1,
            }
        )

        response = self.get_window(days=100)

        self.assertEqual(len(response.data["results"]), 500)
        next_query = parse_qs(urlparse(response.data["next"]).query)
        self.assertEqual(next_query["before"], ["2026-04-02"])

    def test_a_single_day_over_the_cap_is_rejected(self):
        self.create_articles({date(2026, 5, 1): 501})

        response = self.get_window(days=100)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("without splitting the day", str(response.data))

    def test_before_is_an_exclusive_utc_date(self):
        self.create_articles(
            {
                date(2026, 6, 1): 1,
                date(2026, 6, 2): 1,
            }
        )

        response = self.get_window(days=100, before="2026-06-02")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertTrue(
            response.data["results"][0]["published_at"].startswith("2026-06-01")
        )
        self.assertIsNone(response.data["next"])

    def test_invalid_window_params_are_rejected(self):
        for params in (
            {"before": "02-01-2026"},
            {"before": "20260102"},
            {"days": "0"},
            {"days": "many"},
        ):
            with self.subTest(params=params):
                response = self.get_window(**params)
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

    def test_date_window_does_not_run_an_unbounded_count(self):
        self.create_articles({date(2026, 7, 1): 2})

        with CaptureQueriesContext(connection) as queries:
            response = self.get_window(days=100)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(
            any(
                "SELECT COUNT(*) FROM" in query["sql"].upper()
                for query in queries.captured_queries
            )
        )

    def test_newer_articles_do_not_change_a_shared_window(self):
        self.create_articles(
            {
                date(2026, 8, 1): 1,
                date(2026, 8, 2): 1,
                date(2026, 8, 3): 1,
            }
        )
        params = {"days": 100, "before": "2026-08-03"}
        first_response = self.get_window(**params)
        original_urls = {
            item["published_url"] for item in first_response.data["results"]
        }
        self.create_articles({date(2026, 8, 4): 1}, prefix="newer")

        second_response = self.get_window(**params)

        self.assertEqual(
            {item["published_url"] for item in second_response.data["results"]},
            original_urls,
        )

    def test_sparse_history_grows_chunks_up_to_the_cap(self):
        self.create_articles(
            {date(2020, 1, 1): 1, date(2026, 1, 1): 1}
        )

        with CaptureQueriesContext(connection) as queries:
            response = self.get_window(days=100)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 2)
        chunk_sizes = []
        for query in queries.captured_queries:
            sql = query["sql"]
            if "GROUP BY 1 ORDER BY 1 DESC" not in sql:
                continue
            bounds = re.findall(
                r"'(\d{4}-\d{2}-\d{2})T00:00:00\+00:00'", sql
            )
            self.assertEqual(len(bounds), 2)
            start, end = [
                datetime.fromisoformat(bound) for bound in bounds
            ]
            chunk_sizes.append((end - start).days)

        self.assertEqual(chunk_sizes[:5], [31, 62, 124, 248, 366])
        self.assertGreater(len(chunk_sizes), 5)
        self.assertTrue(all(size <= 366 for size in chunk_sizes))

    def test_legacy_limit_offset_pagination_is_unchanged(self):
        self.create_articles({date(2026, 9, 1): 2})

        response = self.get_window(limit=1, offset=0)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(len(response.data["results"]), 1)
