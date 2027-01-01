from datetime import datetime
from zoneinfo import ZoneInfo

import html5lib

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from zanews.articles import models


class CoverageViewTests(TestCase):
    def test_empty_coverage(self):
        response = Client().get(reverse("coverage"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["coverage_data"]["articleCount"], 0)
        self.assertEqual(response.context["coverage_data"]["publications"], [])
        self.assertContains(response, 'id="coverage-data"')
        assertValidHTML(response.content)

    def test_coverage_uses_south_african_months(self):
        publication = models.Publication.objects.create(name="GroundUp", slug="groundup")
        south_africa = ZoneInfo("Africa/Johannesburg")
        for month in (1, 2):
            models.Article.objects.create(
                publication=publication,
                published_url=f"https://example.com/2026/{month}/1",
                title="Test article",
                body_html="<p>Test body</p>",
                retrieved_at=timezone.now(),
                published_at=datetime(2026, month, 1, 0, 30, tzinfo=south_africa),
                spider_name="test",
            )

        response = Client().get(reverse("coverage"))

        self.assertEqual(response.status_code, 200)
        data = response.context["coverage_data"]
        self.assertEqual(data["articleCount"], 2)
        self.assertEqual(data["timezone"], "Africa/Johannesburg")
        self.assertEqual(len(data["publications"]), 1)
        self.assertEqual(
            data["publications"][0]["counts"],
            {"2026-01": 1, "2026-02": 1},
        )
        self.assertContains(response, 'id="coverage-data"')
        assertValidHTML(response.content)


class IndexTestCase(TestCase):
    def test_index(self):
        c = Client()
        response = c.get("/articles")
        self.assertContains(
            response, "index for articles in zanews",
        )
        assertValidHTML(response.content)


def assertValidHTML(string):
    """
    Raises exception if the string is not valid HTML, e.g. has unmatched tags
    that need to be matched.
    """
    parser = html5lib.HTMLParser(strict=True)
    parser.parse(string)
