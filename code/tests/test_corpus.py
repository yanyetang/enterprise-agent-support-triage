from agent.corpus import load_corpus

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
    folder = tmp_path / "hackerrank" / "screen"
    folder.mkdir(parents=True)
    (folder / "123-email-settings.md").write_text(ARTICLE)

    articles = load_corpus(tmp_path)

    assert len(articles) == 1
    assert articles[0].title == "Configure Email Settings for Tests"
    assert articles[0].company == "hackerrank"


def test_skips_index_files(tmp_path):
    folder = tmp_path / "hackerrank" / "screen"
    folder.mkdir(parents=True)
    (folder / "123-email-settings.md").write_text(ARTICLE)
    (tmp_path / "hackerrank" / "index.md").write_text("# HackerRank Knowledge Base\n\n- [Email](screen/123-email-settings.md)\n")

    articles = load_corpus(tmp_path)

    assert [a.path for a in articles] == ["hackerrank/screen/123-email-settings.md"]


def test_body_is_the_text_after_the_frontmatter(tmp_path):
    folder = tmp_path / "hackerrank" / "screen"
    folder.mkdir(parents=True)
    (folder / "123-email-settings.md").write_text(ARTICLE)

    articles = load_corpus(tmp_path)

    assert articles[0].body == "You can change which emails candidates receive."


def test_section_is_the_first_two_breadcrumbs(tmp_path):
    folder = tmp_path / "hackerrank" / "screen"
    folder.mkdir(parents=True)
    (folder / "123-email-settings.md").write_text(ARTICLE)

    articles = load_corpus(tmp_path)

    assert articles[0].section == "Screen / Test Settings"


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
    folder = tmp_path / "hackerrank" / "engage"
    folder.mkdir(parents=True)
    (folder / "7196095057-engage.md").write_text(ARTICLE_WITH_DASHES_IN_URL)

    article = load_corpus(tmp_path)[0]

    assert article.section == "Engage / Campaigns"
    assert article.body == "# HackerRank Engage - Marketing Best Practices"
