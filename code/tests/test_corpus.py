import re

import pytest

from agent.corpus import load_corpus


def write_article(root, rel_path, text):
    """Create root/rel_path, including its folders, containing text."""
    file = root / rel_path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text)


ARTICLE = """---
title: "Configure Email Settings for Tests"
source_url: "https://support.hackerrank.com/articles/2564162886"
breadcrumbs:
  - "Screen"
  - "Test Settings"
---

You can change which emails candidates receive.
"""


def test_loads_one_article_with_its_title_and_company(tmp_path):
    write_article(tmp_path, "hackerrank/screen/123-email-settings.md", ARTICLE)

    articles = load_corpus(tmp_path)

    assert len(articles) == 1
    assert articles[0].title == "Configure Email Settings for Tests"
    assert articles[0].company == "hackerrank"


def test_skips_index_files(tmp_path):
    write_article(tmp_path, "hackerrank/screen/123-email-settings.md", ARTICLE)
    write_article(
        tmp_path, "hackerrank/index.md", "# HackerRank Knowledge Base\n\n- [Email](screen/123-email-settings.md)\n"
    )

    articles = load_corpus(tmp_path)

    assert [a.path for a in articles] == ["hackerrank/screen/123-email-settings.md"]


def test_body_is_the_text_after_the_frontmatter(tmp_path):
    write_article(tmp_path, "hackerrank/screen/123-email-settings.md", ARTICLE)

    articles = load_corpus(tmp_path)

    assert articles[0].body == "You can change which emails candidates receive."


ARTICLE_WITH_DASHES_IN_URL = """---
title: "HackerRank Engage - Marketing Best Practices"
source_url: "https://support.hackerrank.com/articles/7196095057-hackerrank-engage---marketing-best-practices"
breadcrumbs:
  - "Engage"
  - "Campaigns"
---

# HackerRank Engage - Marketing Best Practices
"""


def test_dashes_inside_frontmatter_values_do_not_end_the_frontmatter(tmp_path):
    write_article(tmp_path, "hackerrank/engage/7196095057-engage.md", ARTICLE_WITH_DASHES_IN_URL)

    article = load_corpus(tmp_path)[0]

    assert article.section == "Engage / Campaigns"
    assert article.body == "# HackerRank Engage - Marketing Best Practices"


ARTICLE_WITHOUT_BREADCRUMBS = """---
title: "Dispute Resolution"
source_url: "https://www.visa.co.in/support/small-business/dispute-resolution.html"
---

How to resolve a dispute with a cardholder.
"""


ARTICLE_WITH_THREE_BREADCRUMBS = """---
title: "Greenhouse Integration"
breadcrumbs:
  - "Integrations"
  - "Applicant Tracking Systems"
  - "Greenhouse"
---

Connect HackerRank to Greenhouse.
"""


def test_file_without_closing_frontmatter_line_raises_an_error_naming_the_file(tmp_path):
    write_article(tmp_path, "hackerrank/screen/broken.md", '---\ntitle: "Broken"\n\nNo closing line.\n')

    with pytest.raises(ValueError, match=re.escape("hackerrank/screen/broken.md")):
        load_corpus(tmp_path)


@pytest.mark.parametrize(
    "rel_path, text, expected",
    [
        pytest.param(
            "hackerrank/screen/123-email-settings.md",
            ARTICLE,
            "Screen / Test Settings",
            id="first two breadcrumbs",
        ),
        pytest.param(
            "hackerrank/integrations/123-greenhouse.md",
            ARTICLE_WITH_THREE_BREADCRUMBS,
            "Integrations / Applicant Tracking Systems",
            id="only the first two of three breadcrumbs",
        ),
        pytest.param(
            "visa/support/small-business/dispute-resolution.md",
            ARTICLE_WITHOUT_BREADCRUMBS,
            "Support / Small Business",
            id="folders when there are no breadcrumbs",
        ),
        pytest.param(
            "visa/support.md",
            ARTICLE_WITHOUT_BREADCRUMBS,
            "General",
            id="General directly in the company folder",
        ),
    ],
)
def test_section(tmp_path, rel_path, text, expected):
    write_article(tmp_path, rel_path, text)

    assert load_corpus(tmp_path)[0].section == expected
