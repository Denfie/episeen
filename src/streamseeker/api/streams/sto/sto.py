from cleo.commands.command import Command

from streamseeker.api.streams.platform_stream import PlatformStream


class StoStream(PlatformStream):
    name = "sto"
    urls = ["https://s.to"]
    path_segment = "serie"
    output_segment = "serie"
    # s.to only labels its languages; keep the slugs used so far.
    language_label_slugs = {
        "deutsch": "german",
        "german": "german",
        "englisch": "english",
        "english": "english",
        "japanisch mit deutschen untertiteln": "german-sub",
        "deutsch/japanisch mit deutschen untertiteln": "german-sub",
        "japanisch mit englischen untertiteln": "english-sub",
        "englisch mit deutschen untertiteln": "german-sub",
    }
    title = {
        "de": "<fg=magenta>s.to</>: Suche nach einer TV Serien",
        "en": "<fg=magenta>s.to</>: Search for a TV series"
    }
    description = {
        "de": "Wenn du auf der Suche nach einer Serie bist, gib einfach den Namen ein.",
        "en": "Try to get the best quality for your series. Just search for the series you want to watch."
    }

    def cli(self, cli: Command, cli_type: str="download"):
        if cli_type == "download":
            from streamseeker.api.streams.sto.commands.download import StoDownloadCommand
            command = StoDownloadCommand(cli, self)
            return command.handle()
        else:
            raise ValueError(f"Command {cli_type} is not supported")
