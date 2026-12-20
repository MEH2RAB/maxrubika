import sys
from importlib import import_module
from datetime import datetime

__author__ = "MEHRAB Farahmand"
__version__ = "1.23.0"

_welcome_shown = False
_update_checked = False

DEFAULT_INFO = {
    "message": "Welcome to MAXRubika library for Rubika & Shad Platforms",
    "copyright": f"Copyright © {datetime.now().year} MAXRubika Team - All rights reserved.",
    "github": "https://github.com/MEH2RAB/maxrubika",
    "documents": "https://MEH2RAB.GitHub.io/maxrubika",
    "channel": "https://Rubika.ir/TheMAXRubika"
}

IMPORTS = {
    "Bot": (".TheBot", "Bot"),
    "Client": (".TheClient", "Client"),
    "Messenger": (".TheClient", "Messenger"),
    "Rubino": (".TheRubino", "Rubino"),
    "RubiAI": (".TheRubiAI", "RubiAI"),
    "RubiAi": (".TheRubiAI", "RubiAI"),
    "RubikaAI": (".TheRubiAI", "RubiAI"),
    "RubikaAi": (".TheRubiAI", "RubiAI"),
    "Shad": (".TheShad", "Shad"),
    "RubikaTV": (".TV", "RubikaTV")
}

def __getattr__(name):
    item = IMPORTS.get(name)
    if item is None:
        available = ", ".join(sorted(IMPORTS.keys()))
        raise AttributeError(
            f"module {__name__!r} has no attribute {name!r}. Available: {available}"
        )

    module_name, attribute_name = item
    module = import_module(module_name, __name__)
    value = getattr(module, attribute_name)

    globals()[name] = value
    del IMPORTS[name]
    return value

def __dir__():
    return sorted(set(globals()) | set(IMPORTS))

__all__ = [
    "Bot", "Client", "Messenger",
    "Rubino", "RubiAI", "RubiAi", "RubikaAI", "RubikaAi",
    "Shad", "RubikaTV",
    "show_welcome_message", "check_for_updates", "show_announcements",
    "__author__", "__version__"
]

def show_welcome_message(show_welcome=True):
    global _welcome_shown, _update_checked

    data = None
    try:
        import json
        from urllib.request import Request, urlopen

        url = "https://mirror.max-server.ir/maxrubika/version"
        headers = {"User-Agent": "Mozilla/5.0 (Linux; Android 15) AppleWebKit/537.36 Chrome/130.0.0.0 Mobile Safari/537.36"}

        req = Request(url, headers=headers)
        with urlopen(req, timeout=2) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception:
        data = None

    if show_welcome and not _welcome_shown:
        from rich.console import Console
        from rich.text import Text

        info = DEFAULT_INFO if data is None else data

        lines = []

        message = info.get("message")
        if message:
            lines.append((message, "bold magenta"))

        copyright_text = info.get("copyright")
        if copyright_text:
            lines.append((copyright_text, "cyan"))

        github = info.get("github")
        if github:
            lines.append((f"Github: {github}", "green underline"))

        channel = info.get("channel")
        if channel:
            lines.append((f"Channel: {channel}", "bright_blue underline"))

        documents = info.get("documents")
        if documents:
            lines.append((f"Document: {documents}", "yellow underline"))

        if lines:
            console = Console()
            text = Text()
            for i, (line, style) in enumerate(lines):
                if i > 0:
                    text.append("\n")
                text.append(line, style=style)
            console.print(text)
            console.print()

        _welcome_shown = True

    if not _update_checked:
        _update_checked = True
        check_for_updates(__version__, data)

def check_for_updates(current_version_str, data=None):
    try:
        if not data:
            return

        latest_version_str = data.get("version")
        if not latest_version_str:
            return

        def parse_version(version):
            return tuple(map(int, version.split(".")))

        if parse_version(latest_version_str) > parse_version(current_version_str):
            from rich.console import Console
            from rich.text import Text

            is_forced = data.get("force_update") is True

            update_console = Console(stderr=True)
            update_msg = Text()

            if is_forced:
                update_msg.append(
                    f"MAXRubika requires an update! (v{current_version_str} → v{latest_version_str})\n",
                    style="bold bright_red",
                )
            else:
                update_msg.append(
                    f"A new version of MAXRubika is available! (v{current_version_str} → v{latest_version_str})\n",
                    style="bold bright_red",
                )

            if (data.get("has_changes") and data.get("changelog") and not data.get("is_changelog_long")) or (is_forced and data.get("changelog")):
                update_msg.append("\nRelease Notes: ", style="bold bright_cyan")
                update_msg.append(data["changelog"] + "\n")

            if is_forced:
                update_msg.append(
                    "\nPlease update the library first.\n",
                    style="bold blue",
                )

            update_msg.append("\nRun: ", style="white")
            update_msg.append("pip install maxrubika --upgrade\n", style="gold1")
            update_console.print(update_msg)

            if is_forced:
                sys.exit(1)

        show_announcements(data.get("announcements"))

    except SystemExit:
        raise
    except Exception:
        pass

def show_announcements(announcements):
    if not announcements:
        return

    from rich.console import Console
    from rich.text import Text

    console = Console(stderr=True)
    msg = Text()
    msg.append("Notices:\n", style="bold bright_cyan")
    for item in announcements:
        msg.append(f"● {item}\n")
    console.print(msg)