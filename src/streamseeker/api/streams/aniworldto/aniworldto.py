from cleo.commands.command import Command

from streamseeker.api.streams.platform_stream import PlatformStream


class AniworldtoStream(PlatformStream):
    name = "aniworldto"
    urls = ["https://aniworld.to"]
    path_segment = "anime"
    output_segment = "anime"
    # Same slugs as before the 2026 redesign (they used to be the flag SVG
    # names), so file names and existing queue/library entries stay valid.
    language_id_slugs = {
        "1": "german",            # Deutsch · Synchron
        "2": "japanese-english",  # Englisch · Untertitel (ja+en)
        "3": "japanese-german",   # Deutsch · Untertitel (ja+de)
    }
    title = {
        "de": "<fg=magenta>AniWorld.to</>: Suche nach einem Anime",
        "en": "<fg=magenta>AniWorld.to</>: Search for an anime"
    }
    description = {
        "de": "Wenn du nach einem Anime suchen möchtest, gib bitte den Namen des Animes ein.",
        "en": "If you want to search for an anime, please enter the name of the anime you want to search for."
    }

    def cli(self, cli: Command, cli_type: str="download"):
        if cli_type == "download":
            from streamseeker.api.streams.aniworldto.commands.download import AniworldtoDownloadCommand
            command = AniworldtoDownloadCommand(cli, self)
            return command.handle()
        else:
            raise ValueError(f"Command {cli_type} is not supported")
