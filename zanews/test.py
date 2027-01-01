import json
from pathlib import Path

import html5lib

from django.conf import settings
from django.test import Client, TestCase


class IndexTestCase(TestCase):
    def test_index(self):
        c = Client()
        response = c.get("/")
        self.assertContains(response, "Article coverage by month")
        self.assertContains(response, 'id="coverage-data"')
        self.assertTemplateUsed(response, "coverage.html")
        self.assertEqual(response.context["coverage_data"]["articleCount"], 0)
        assertValidHTML(response.content)

    def test_deploy_healthcheck_matches_homepage(self):
        manifest = json.loads((Path(settings.ROOT_DIR) / "app.json").read_text())
        check = manifest["healthchecks"]["web"][0]
        self.assertEqual(check["path"], "/")

        response = Client().get(check["path"])

        self.assertContains(response, check["content"])


def assertValidHTML(string):
    """
    Raises exception if the string is not valid HTML, e.g. has unmatched tags
    that need to be matched.
    """
    parser = html5lib.HTMLParser(strict=True)
    parser.parse(string)
