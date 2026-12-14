"""Shared scraper for aniworld.to and s.to.

Both sites run on the same platform and, since their 2026 redesign, serve the
same markup:

- series pages at ``/<segment>/<slug>`` (``anime`` or ``serie``), seasons at
  ``/staffel-N``, episodes at ``/staffel-N/episode-M``; movies/specials live
  in season 0 (the old ``/filme/film-N`` URLs answer 404)
- one ``<button class="link-box">`` per provider/language combination,
  carrying ``data-provider-name``, ``data-language-id``,
  ``data-language-label`` and a ``data-play-url`` redirect
- a JSON search at ``/api/search/suggest?term=``

Concrete streams only declare their URL segment, download folder and
language slugs. This module sits outside the stream folders, so the
StreamFactory never registers the base class itself.
"""

import os
import re

from streamseeker.api.streams.stream_base import StreamBase
from streamseeker.api.providers.provider_factory import ProviderFactory
from streamseeker.api.core.exceptions import ProviderError, LanguageError, DownloadExistsError, LinkUrlError
from streamseeker.api.core.request_handler import RequestHandler

from streamseeker.api.core.logger import Logger
logger = Logger().instance()


class PlatformStream(StreamBase):
    # URL segment in front of the slug ("anime" / "serie").
    path_segment: str = None
    # Folder below the output folder ("anime" / "serie").
    output_segment: str = None
    # data-language-id -> slug. Preferred: the id is the stable identifier.
    language_id_slugs: dict = {}
    # Lowercased data-language-label -> slug. Used when the id is unknown.
    language_label_slugs: dict = {}

    def __init__(self):
        super().__init__()
        self._provider_factory = ProviderFactory()

    # ----- URLs ------------------------------------------------------------

    def base_url(self) -> str:
        """Site address: the config key ``<stream>_base_url`` (e.g. a
        mirror IP when the domain does not resolve) or the default domain."""
        configured = (getattr(self, "config", None) or {}).get(f"{self.name}_base_url")
        return (configured or self.urls[0]).rstrip("/")

    def build_url(self, name, default_url=0):
        return f"{self.base_url()}/{self.path_segment}/{name}"

    def _page_url(self, name, type, season, episode=0) -> str:
        """URL of the episode page that holds the player for one item.

        Movies (``type == "filme"``, number passed as ``season``) moved into
        season 0, so old queue items keep working.
        """
        base = self.build_url(name)
        match type:
            case "filme":
                return f"{base}/staffel-0/episode-{season or 1}"
            case "staffel":
                return f"{base}/staffel-{season}/episode-{episode or 1}"
            case _:
                raise ValueError(f"Type {type} is not supported")

    def _link_pattern(self, name) -> re.Pattern:
        # Accepts the pre-2026 "/<segment>/stream/<slug>" form as well.
        return re.compile(
            rf"/{self.path_segment}/(?:stream/)?{re.escape(name)}"
            r"/staffel-(?P<season>\d+)(?:/episode-(?P<episode>\d+))?(?![\w-])"
        )

    def _soup(self, url):
        request = self.request(url)
        if request is None:
            return None
        return RequestHandler().soup(request['plain_html'])

    def _page_links(self, soup) -> list[str]:
        """All in-page link targets: anchors plus the clickable episode rows
        (``<tr onclick="window.location='…'">``)."""
        targets = [str(a.get("href", "")) for a in soup.find_all("a")]
        targets += [str(e.get("onclick", "")) for e in soup.find_all(attrs={"onclick": True})]
        return targets

    # ----- Search ------------------------------------------------------------

    def search(self, name):
        series = self.search_seasons(name, "staffel")
        if len(series) == 0:
            return None
        return {
            "types": ["staffel"],
            "movies": [],
            "series": series,
        }

    def search_query(self, search_term):
        """Search the site. Returns ``[{"name", "link"}]`` where ``link`` is
        the slug, or None when the request fails."""
        request = self.request_json(f"{self.base_url()}/api/search/suggest?term={search_term}")
        if request is None or not isinstance(request.get('json'), dict):
            return None
        results = []
        for show in request['json'].get('shows') or []:
            slug = str(show.get('url') or "").rstrip("/").rsplit("/", 1)[-1]
            if slug:
                results.append({"name": show.get('name') or slug, "link": slug})
        return results

    def search_details(self, name, type, season_movie, episode):
        return {
            "providers": self.search_providers(name, type, season_movie, episode),
            "languages": self.seach_languages(name, type, season_movie, episode),
        }

    def search_types(self, name):
        return ["staffel"] if self.search_seasons(name, "staffel") else []

    def search_seasons(self, name, type="staffel"):
        """Season numbers of a show, including 0 (movies/specials). For
        ``type == "filme"`` the movie numbers, i.e. the episodes of season 0."""
        if type == "filme":
            return self.search_episodes(name, "staffel", 0)
        if type != "staffel":
            raise ValueError(f"Type {type} is not supported")
        soup = self._soup(self.build_url(name))
        if soup is None:
            return []
        pattern = self._link_pattern(name)
        seasons = set()
        for target in self._page_links(soup):
            for match in pattern.finditer(target):
                seasons.add(int(match.group('season')))
        return sorted(seasons)

    def search_episodes(self, name, type, season):
        if type != "staffel":
            raise ValueError(f"Type {type} does not have episodes")
        soup = self._soup(f"{self.build_url(name)}/staffel-{season}")
        if soup is None:
            return []
        pattern = self._link_pattern(name)
        episodes = set()
        for target in self._page_links(soup):
            for match in pattern.finditer(target):
                if match.group('episode') and int(match.group('season')) == int(season):
                    episodes.add(int(match.group('episode')))
        return sorted(episodes)

    def search_providers(self, name, type, season, episode=0) -> dict:
        url = self._page_url(name, type, season, episode)
        soup = self._soup(url)
        result = {}
        if soup is None:
            return result
        for button in soup.find_all('button', class_='link-box'):
            provider_name = (button.get('data-provider-name') or "").strip()
            provider = provider_name.lower()
            if not provider or provider in result:
                continue
            try:
                provider_obj = self._provider_factory.get(provider, source_url=url)
            except ProviderError:
                continue
            result[provider] = {
                "title": provider_name,
                "priority": provider_obj.get_priority(),
            }
        return dict(sorted(result.items(), key=lambda item: item[1]['priority']))

    def language_slug(self, language_id: str, label: str) -> str:
        """Slug used in file names and queue entries for one site language."""
        return (self.language_id_slugs.get(language_id)
                or self.language_label_slugs.get(label.lower())
                or label.lower())

    def seach_languages(self, name, type, season=0, episode=0) -> dict:
        soup = self._soup(self._page_url(name, type, season, episode))
        if soup is None:
            return None
        result: dict = {}
        for button in soup.find_all('button', class_='link-box'):
            lang_id = (button.get('data-language-id') or "").strip()
            label = (button.get('data-language-label') or "").strip()
            if not lang_id or not label:
                continue
            slug = self.language_slug(lang_id, label)
            if slug not in result:
                result[slug] = {"key": lang_id, "title": label}
        return result or None

    # ----- Download ----------------------------------------------------------

    def build_file_path(self, name: str, type: str, season: int, episode: int, language: str) -> str:
        output_struct = [self.config.get("output_folder"), self.output_segment, name]
        match type:
            case "filme":
                file_name = f"{name}-movie-{season}-{language}.mp4"
                output_struct.append("movies")
            case "staffel":
                output_struct.append(f"Season {season}")
                file_name = f"{name}-s{season}e{episode}-{language}.mp4"
            case _:
                raise ValueError(f"Type {type} is not supported")
        output_struct.append(file_name)
        return os.sep.join(output_struct)

    def download(self, name: str, preferred_provider: str, language: str, type: str, season: int, episode: int=0, url: str=None):
        url = self._page_url(name, type, season, episode)
        output_file = self.build_file_path(name, type, season, episode, language)

        languages = self.seach_languages(name, type, season, episode)
        if languages is None or languages.get(language) is None:
            self.download_error(f"[{self.name}::{language}::{preferred_provider}::no-link]", url)
            raise LanguageError(f"Language <fg=red>{language}</> is not available for {name} -> <fg=cyan>{url}</>")

        if self.config.get("output_folder_year"):
            year = self._get_year(url)
            if year is not None:
                parts = output_file.split(os.sep)
                parts.insert(-1, year)
                output_file = os.sep.join(parts)

        if self.is_downloaded(output_file):
            raise DownloadExistsError(f"File {output_file} already exists")

        providers = self.search_providers(name, type, season, episode)
        if preferred_provider in providers:
            providers = {preferred_provider: providers.pop(preferred_provider), **providers}
        else:
            logger.error(f"Your preferred provider <fg=red>{preferred_provider}</> is not available")

        language_key = languages[language]["key"]
        found_link = False
        for provider_key, provider in providers.items():
            try:
                redirect_url = self._get_redirect_url(url, language_key, provider.get("title"))
            except LinkUrlError:
                # This hoster does not offer the language; try the next one.
                continue
            found_link = True
            try:
                provider_class = self._provider_factory.get(provider_key)
                provider_class.set_config(self.config)
                return provider_class.download(redirect_url, output_file)
            except ProviderError:
                logger.error(f"<fg=yellow>Provider '{provider.get('title')}' failed. Try next provider in list.</>")
                continue

        self.download_error(f"[{self.name}::{language}::{preferred_provider}]", url)
        if not found_link:
            raise LinkUrlError(f"No hoster offers language {language} -> <fg=cyan>{url}</>")
        logger.error(f"<fg=yellow>No provider works for {output_file}.</>")
        raise ProviderError(f"No provider works for {output_file}")

    def _get_redirect_url(self, url, language_key, provider):
        """Provider URL behind the link-box button for one language/provider.
        The button's ``data-play-url`` is a ``/r?t=<token>`` redirect; it is
        followed once so callers get the provider URL directly."""
        soup = self._soup(url)
        provider_norm = (provider or "").lower()
        for button in (soup.find_all('button', class_='link-box') if soup else []):
            if (button.get('data-language-id') or "").strip() != str(language_key):
                continue
            if (button.get('data-provider-name') or "").strip().lower() != provider_norm:
                continue
            play_url = (button.get('data-play-url') or "").strip()
            if not play_url:
                continue
            if play_url.startswith("/"):
                play_url = self.base_url() + play_url
            try:
                resolved = self.request(play_url)
                # request() stores the post-redirect URL under "referer".
                return (resolved or {}).get('referer') or play_url
            except Exception:
                # Provider extractors follow the 302 themselves as well.
                return play_url

        raise LinkUrlError(f"Could not find a Link for <fg=red>{provider}</> and language {language_key} -> <fg=cyan>{url}</>")

    def _get_year(self, url):
        """First year of the show, or None. The redesign shows it as the
        first link in the series info card ("2019 - 2026")."""
        soup = self._soup(url)
        if soup is None:
            return None
        for link in soup.select(".series-info-card__meta a"):
            text = link.get_text(strip=True)
            if re.fullmatch(r"(19|20)\d{2}", text):
                return text
        legacy = soup.find("span", {"itemprop": "startDate"})
        if legacy is not None:
            return legacy.get_text(strip=True)
        logger.error("<fg=red>Could not find year of the show.</>")
        return None
