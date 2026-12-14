"""
Tests for the shared aniworld.to / s.to scraper (PlatformStream) against
fixtures of the 2026 markup. Requests are stubbed per URL; nothing touches
the network.
"""

import pytest

from streamseeker.api.core.helpers import Singleton
from streamseeker.api.core.exceptions import LanguageError, ProviderError


SERIES_HTML = """
<nav id="season-nav"><ul>
  <li><a href="/anime/show/staffel-0">Filme</a></li>
  <li><a class="is-current" href="/anime/show/staffel-1">1</a></li>
  <li><a href="/anime/show/staffel-2">2</a></li>
</ul></nav>
<a href="/anime/other-show/staffel-7">related show</a>
<a href="/anime/show-extra/staffel-9">slug prefix of another show</a>
<table><tbody>
  <tr class="episode-row" onclick="window.location='/anime/show/staffel-1/episode-1'"><th>1</th></tr>
  <tr class="episode-row" onclick="window.location='/anime/show/staffel-1/episode-2'"><th>2</th></tr>
</tbody></table>
"""

SEASON1_HTML = """
<a href="/anime/show/staffel-1/episode-1">1</a>
<a href="/anime/show/staffel-1/episode-2">2</a>
<tr class="episode-row" onclick="window.location='/anime/show/staffel-1/episode-3'"></tr>
<a href="/anime/show/staffel-2/episode-1">next season</a>
"""

EPISODE_HTML = """
<div class="series-info-card__meta"><a href="/x">2019</a> - <a href="/y">2026</a></div>
<button class="link-box" data-provider-name="Filemoon" data-language-id="1"
        data-language-label="Deutsch · Synchron" data-play-url="/r?t=f1"></button>
<button class="link-box" data-provider-name="VOE" data-language-id="1"
        data-language-label="Deutsch · Synchron" data-play-url="/r?t=v1"></button>
<button class="link-box" data-provider-name="VOE" data-language-id="3"
        data-language-label="Deutsch · Untertitel" data-play-url="/r?t=v3"></button>
<button class="link-box" data-provider-name="NoSuchHoster" data-language-id="2"
        data-language-label="Englisch · Untertitel" data-play-url="/r?t=n2"></button>
"""


def _reset_singleton(cls):
    Singleton._instances.pop(cls, None)


def _stub_requests(stream, pages: dict, json_pages: dict = None):
    """Serve ``pages[url]`` as HTML; unknown URLs behave like a failed request."""
    calls = []

    def request(url, headers=None, impersonate=False):
        calls.append(url)
        if url.startswith("https://aniworld.to/r?t="):
            return {"plain_html": "", "referer": "https://voe.example/e/" + url.rsplit("=", 1)[1]}
        if url not in pages:
            return None
        return {"plain_html": pages[url], "referer": url}

    def request_json(url, headers=None):
        calls.append(url)
        data = (json_pages or {}).get(url)
        return None if data is None else {"json": data}

    stream.request = request
    stream.request_json = request_json
    return calls


@pytest.fixture()
def aniworld():
    from streamseeker.api.streams.aniworldto.aniworldto import AniworldtoStream
    _reset_singleton(AniworldtoStream)
    stream = AniworldtoStream()
    stream.set_config({"output_folder": "downloads"})
    yield stream
    _reset_singleton(AniworldtoStream)


@pytest.fixture()
def sto():
    from streamseeker.api.streams.sto.sto import StoStream
    _reset_singleton(StoStream)
    stream = StoStream()
    stream.set_config({"output_folder": "downloads"})
    yield stream
    _reset_singleton(StoStream)


BASE = "https://aniworld.to/anime/show"


def test_factory_registers_only_concrete_streams():
    from streamseeker.api.streams.stream_factory import StreamFactory
    names = sorted(s.get_name() for s in StreamFactory().get_all())
    assert names == ["aniworldto", "sto"]


def test_build_url_uses_new_layout(aniworld, sto):
    assert aniworld.build_url("show") == BASE
    assert sto.build_url("show") == "https://s.to/serie/show"


def test_page_url_maps_movies_to_season_zero(aniworld):
    assert aniworld._page_url("show", "filme", 2) == f"{BASE}/staffel-0/episode-2"
    assert aniworld._page_url("show", "filme", 0) == f"{BASE}/staffel-0/episode-1"
    assert aniworld._page_url("show", "staffel", 1, 0) == f"{BASE}/staffel-1/episode-1"
    assert aniworld._page_url("show", "staffel", 3, 4) == f"{BASE}/staffel-3/episode-4"


def test_search_seasons_includes_season_zero_and_ignores_other_shows(aniworld):
    _stub_requests(aniworld, {BASE: SERIES_HTML})
    assert aniworld.search_seasons("show") == [0, 1, 2]
    assert aniworld.search("show") == {"types": ["staffel"], "movies": [], "series": [0, 1, 2]}


def test_search_returns_none_when_page_missing(aniworld):
    _stub_requests(aniworld, {})
    assert aniworld.search("show") is None
    assert aniworld.search_types("show") == []


def test_search_episodes_reads_links_and_rows_of_that_season_only(aniworld):
    _stub_requests(aniworld, {f"{BASE}/staffel-1": SEASON1_HTML})
    assert aniworld.search_episodes("show", "staffel", 1) == [1, 2, 3]


def test_movie_numbers_are_season_zero_episodes(aniworld):
    html = '<a href="/anime/show/staffel-0/episode-1"></a><a href="/anime/show/staffel-0/episode-2"></a>'
    _stub_requests(aniworld, {f"{BASE}/staffel-0": html})
    assert aniworld.search_seasons("show", "filme") == [1, 2]


def test_aniworld_languages_keep_legacy_slugs(aniworld):
    _stub_requests(aniworld, {f"{BASE}/staffel-1/episode-1": EPISODE_HTML})
    langs = aniworld.seach_languages("show", "staffel", 1, 1)
    assert langs == {
        "german": {"key": "1", "title": "Deutsch · Synchron"},
        "japanese-german": {"key": "3", "title": "Deutsch · Untertitel"},
        "japanese-english": {"key": "2", "title": "Englisch · Untertitel"},
    }


def test_sto_languages_map_labels():
    from streamseeker.api.streams.sto.sto import StoStream
    stream = StoStream()
    assert stream.language_slug("1", "Deutsch") == "german"
    assert stream.language_slug("2", "Englisch") == "english"
    assert stream.language_slug("9", "Klingonisch") == "klingonisch"


def test_providers_skip_unknown_and_sort_by_priority(aniworld):
    _stub_requests(aniworld, {f"{BASE}/staffel-1/episode-1": EPISODE_HTML})
    providers = aniworld.search_providers("show", "staffel", 1, 1)
    assert list(providers) == ["voe", "filemoon"]
    assert providers["voe"]["title"] == "VOE"


def test_redirect_url_follows_play_url_for_language_and_provider(aniworld):
    _stub_requests(aniworld, {f"{BASE}/staffel-1/episode-1": EPISODE_HTML})
    url = f"{BASE}/staffel-1/episode-1"
    assert aniworld._get_redirect_url(url, "3", "VOE") == "https://voe.example/e/v3"
    assert aniworld._get_redirect_url(url, "1", "filemoon") == "https://voe.example/e/f1"


def test_redirect_url_raises_without_matching_button(aniworld):
    from streamseeker.api.core.exceptions import LinkUrlError
    _stub_requests(aniworld, {f"{BASE}/staffel-1/episode-1": EPISODE_HTML})
    with pytest.raises(LinkUrlError):
        aniworld._get_redirect_url(f"{BASE}/staffel-1/episode-1", "2", "VOE")


def test_year_from_info_card(aniworld):
    _stub_requests(aniworld, {f"{BASE}/staffel-1/episode-1": EPISODE_HTML})
    assert aniworld._get_year(f"{BASE}/staffel-1/episode-1") == "2019"


def test_search_query_maps_suggest_api(aniworld):
    _stub_requests(aniworld, {}, {
        "https://aniworld.to/api/search/suggest?term=show": {
            "shows": [{"name": "Show", "url": "/anime/show", "year": 2019}],
            "episodes": [],
        },
    })
    assert aniworld.search_query("show") == [{"name": "Show", "link": "show"}]


def test_search_query_returns_none_on_failure(aniworld):
    _stub_requests(aniworld, {})
    assert aniworld.search_query("show") is None


def test_download_rejects_unavailable_language(aniworld):
    _stub_requests(aniworld, {f"{BASE}/staffel-1/episode-1": EPISODE_HTML})
    aniworld.download_error = lambda *a, **k: None
    with pytest.raises(LanguageError):
        aniworld.download("show", "voe", "english", "staffel", 1, 1)


def test_download_tries_providers_and_raises_when_all_fail(aniworld, monkeypatch):
    _stub_requests(aniworld, {f"{BASE}/staffel-1/episode-1": EPISODE_HTML})
    aniworld.download_error = lambda *a, **k: None
    aniworld.is_downloaded = lambda path: False

    tried = []

    class FailingProvider:
        def __init__(self, key):
            self.key = key

        def set_config(self, config):
            pass

        def download(self, url, output_file):
            tried.append((self.key, url, output_file))
            raise ProviderError("broken")

    monkeypatch.setattr(aniworld._provider_factory, "get",
                        lambda name, source_url=None: type("P", (), {"get_priority": lambda self: 1})()
                        if source_url else FailingProvider(name))

    with pytest.raises(ProviderError):
        aniworld.download("show", "filemoon", "german", "staffel", 1, 1)

    # Preferred provider first, both with the German link of that provider.
    assert [t[0] for t in tried] == ["filemoon", "voe"]
    assert tried[0][1] == "https://voe.example/e/f1"
    assert tried[0][2].endswith("show-s1e1-german.mp4")


def test_download_raises_link_error_when_no_hoster_has_the_language(aniworld, monkeypatch):
    from streamseeker.api.core.exceptions import LinkUrlError
    # Language 2 is listed, but only by a hoster StreamSeeker cannot use.
    _stub_requests(aniworld, {f"{BASE}/staffel-1/episode-1": EPISODE_HTML})
    aniworld.download_error = lambda *a, **k: None
    aniworld.is_downloaded = lambda path: False
    with pytest.raises(LinkUrlError):
        aniworld.download("show", "voe", "japanese-english", "staffel", 1, 1)
