"""
CLI entry point for navigating XML/HTML documents in a virtual file system.

Copyright (c) 2026 hwblx
"""

import argparse
from pathlib import Path
import sys

from prompt_toolkit import PromptSession
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.shortcuts import CompleteStyle

from xhsh.control import COMMANDS, CommandResult, dispatch_command
from xhsh.model import VirtualFileSystem
from xhsh.completer import Completer

__version__ = "0.1.0"


def get_prompt(vfs):
    """Return the CLI prompt string showing the current virtual path."""
    path = vfs.build_path(vfs.cwd)
    return f"{path}> "


def create_key_bindings():
    """Create key bindings ensuring Tab triggers completion instead of indentation."""
    kb = KeyBindings()

    @kb.add("c-i")
    @kb.add("tab")
    def _(event):
        buf = event.app.current_buffer
        if buf.complete_state:
            buf.complete_next()
        else:
            buf.start_completion(select_first=True)

    @kb.add("s-tab")
    def _(event):
        buf = event.app.current_buffer
        if buf.complete_state:
            buf.complete_previous()

    return kb


def parse_args(argv=None):
    """Parse command line arguments for the CLI."""
    parser = argparse.ArgumentParser(
        prog="xhsh",
        description="Navigate XML and HTML documents like a virtual file system."
    )
    parser.add_argument(
        "target",
        nargs="?",
        help="Optional XML/HTML file path or URL to mount on startup."
    )
    parser.add_argument(
        "--name",
        "-n",
        default=None,
        help="Mount name for the target document (defaults to filename stem or 'doc')."
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Mount sample data files (homepage and menu) for quick inspection."
    )
    parser.add_argument(
        "--version",
        "-v",
        action="version",
        version=f"%(prog)s {__version__}"
    )
    return parser.parse_args(argv)


def main(argv=None):
    """Main event loop for the CLI interface."""
    args = parse_args(argv)
    vfs = VirtualFileSystem()

    if args.debug:
        dispatch_command('mount homepage ./data/homepage.html', vfs)
        dispatch_command('mount menu ./data/menu.xml', vfs)
    elif args.target:
        target = args.target
        is_url = target.startswith("http://") or target.startswith("https://")
        mount_name = args.name or (Path(target).stem if not is_url else "doc")

        cmd = f"mount-url {mount_name} {target}" if is_url else f"mount {mount_name} {target}"
        result, _ = dispatch_command(cmd, vfs)
        if result and result.error:
            print(f"[error] {result.error}", file=sys.stderr)
        elif result and result.output:
            print(result.output)

    commands = list(COMMANDS.keys()) + ["exit", "quit"]
    comp = Completer(vfs=vfs, commands=commands)
    kb = create_key_bindings()
    session = PromptSession(
        completer=comp,
        key_bindings=kb,
        complete_while_typing=False,
        complete_style=CompleteStyle.READLINE_LIKE,
    )

    while True:
        prompt_text = get_prompt(vfs)

        try:
            cmdline = session.prompt(ANSI(prompt_text))
        except (KeyboardInterrupt, EOFError):
            print("\nbye")
            break

        if not cmdline.strip():
            continue

        result, done = dispatch_command(cmdline, vfs)

        if isinstance(result, CommandResult):
            if result.error:
                print(f"[error] {result.error}")
            elif result.output:
                print(result.output)
        elif result is not None:
            print(result)

        if done:
            break


if __name__ == "__main__":
    main()
