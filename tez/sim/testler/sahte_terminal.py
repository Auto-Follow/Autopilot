"""A stand-in for GNOME Terminal in the tests of sim-baslat and sim-kapat; it opens no window.

A small shell script named gnome-terminal runs it (sahte_terminal.py gnome-terminal <arguments>). It reads the
configuration sim-baslat wrote, as GNOME Terminal reads it, and runs the command of each tab in a terminal of its own:
a pseudo terminal, as the real terminal makes, so that Ctrl+C, job control and the title work as there. A tab closes
when its command ends (as GNOME Terminal does by default), and the stand-in ends with its last tab.

It writes into the folder in SAHTE_TERMINAL:
  cagrilar.jsonl   a line for each call: the name, the arguments and the variables of the environment sim-baslat sets
  gnome-terminal.json   the tabs it read: their window, title, command; which one is active
  <TITLE>.ekran    what the terminal of the tab showed, as it came
  sekmeler.json    the pid of each tab's first process (the leader of the tab's session), once all have started
  sunucu           the pid of the stand-in's server, which holds the tabs' terminals: killed, the window breaks down
                   (as a terminal that crashes), and the tabs get SIGHUP from the system
  oturumlar        the server's pid and those of its tabs' first processes, a line each, for every call: what a test
                   ends at its end, also when it called the terminal twice
and reads the named pipe yaz: lines of JSON ["<TITLE>", "<text>"], typed into that tab ("\\u0003" is Ctrl+C).

The client returns once its tabs run, as the real one does (it hands them to its server, gnome-terminal-server), and
the tabs go on in the background.
"""

import fcntl
import json
import os
import pty
import select
import struct
import sys
import termios
from pathlib import Path

FOLDER = Path(os.environ["SAHTE_TERMINAL"])
SEEN = ["SIM_PENCERE_SH", "SIM_PENCERE_KLASOR", "GNOME_TERMINAL_SCREEN", "SHELL"]
ROWS, COLUMNS = 30, 120

Tab = dict[str, object]


def gnome_terminal_tabs(arguments: list[str]) -> list[Tab]:
    """The tabs of the windows in --load-config=<file>, read with GLib as GNOME Terminal reads them: each Command
    unescaped (g_strcompress) and split as a shell would (g_shell_parse_argv), and run as it is."""
    from gi.repository import GLib

    path = next(argument.split("=", 1)[1] for argument in arguments if argument.startswith("--load-config="))
    keys = GLib.KeyFile()
    keys.load_from_file(path, GLib.KeyFileFlags.NONE)
    group = "GNOME Terminal Configuration"
    assert keys.get_integer(group, "Version") >= 1 and keys.get_integer(group, "CompatVersion") == 1
    tabs: list[Tab] = []
    for window in keys.get_string_list(group, "Windows"):
        active = keys.get_string(window, "ActiveTerminal")
        for name in keys.get_string_list(window, "Terminals"):
            _, argv = GLib.shell_parse_argv(GLib.strcompress(keys.get_string(name, "Command")))
            tabs.append(
                {"window": window, "title": keys.get_string(name, "Title"), "argv": argv, "active": name == active}
            )
    (FOLDER / "gnome-terminal.json").write_text(json.dumps(tabs, ensure_ascii=False, indent=1))
    return tabs


def start(tab: Tab) -> None:
    """Runs the tab's command in a new pseudo terminal; the command leads a session of its own, the terminal is its."""
    pid, master = pty.fork()
    if pid == 0:
        try:
            os.execvpe(tab["argv"][0], tab["argv"], {**os.environ, "TERM": "xterm-256color", "COLORTERM": "truecolor"})
        finally:
            os._exit(127)
    fcntl.ioctl(master, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLUMNS, 0, 0))
    tab.update(pid=pid, master=master, screen=(FOLDER / f"{tab['title']}.ekran").open("ab", buffering=0))


def run(tabs: list[Tab], started: int | None = None) -> None:
    """Shows what the tabs write and types what comes through yaz, until every tab has closed. started: a pipe to
    close when the tabs run (gnome-terminal's client returns then)."""
    for tab in tabs:
        start(tab)
    (FOLDER / "sekmeler.json").write_text(json.dumps({tab["title"]: tab["pid"] for tab in tabs}, ensure_ascii=False))
    with (FOLDER / "oturumlar").open("a") as leaders:
        leaders.write("".join(f"{tab['pid']}\n" for tab in tabs))
    if started is not None:
        os.close(started)
    typed = FOLDER / "yaz"
    if not typed.exists():
        os.mkfifo(typed)
    pipe = os.open(typed, os.O_RDWR | os.O_NONBLOCK)  # also a writer: it never reads an end
    lines = b""
    open_tabs = {tab["master"]: tab for tab in tabs}
    while open_tabs:
        ready, _, _ = select.select([*open_tabs, pipe], [], [], 0.1)
        for master in ready:
            if master == pipe:
                lines += os.read(pipe, 65536)
                *whole, lines = lines.split(b"\n")
                for line in whole:
                    title, text = json.loads(line)
                    os.write(next(tab for tab in tabs if tab["title"] == title)["master"], text.encode())
                continue
            try:
                data = os.read(master, 65536)
            except OSError:  # EIO: nothing has the tab's terminal open any more
                data = b""
            open_tabs[master]["screen"].write(data)
        # The tab closes when its command (the session's leader) ends, as the real terminals do: the terminal goes,
        # and what still runs in it gets SIGHUP.
        for master, tab in list(open_tabs.items()):
            if os.waitpid(tab["pid"], os.WNOHANG)[0]:
                while select.select([master], [], [], 0)[0]:
                    try:
                        data = os.read(master, 65536)
                    except OSError:
                        break
                    if not data:
                        break
                    tab["screen"].write(data)
                os.close(master)
                del open_tabs[master]


def main() -> None:
    name, arguments = sys.argv[1], sys.argv[2:]
    with (FOLDER / "cagrilar.jsonl").open("a") as calls:
        environment = {key: os.environ[key] for key in SEEN if key in os.environ}
        calls.write(json.dumps({"name": name, "arguments": arguments, "environment": environment}) + "\n")
    assert name == "gnome-terminal", name
    tabs = gnome_terminal_tabs(arguments)
    started, done = os.pipe()
    if os.fork():
        os.close(done)
        os.read(started, 1)  # the server has the tabs: the client returns
        return
    os.close(started)
    os.setsid()
    null = os.open(os.devnull, os.O_RDWR)
    for stream in (0, 1, 2):
        os.dup2(null, stream)
    (FOLDER / "sunucu").write_text(f"{os.getpid()}\n")
    with (FOLDER / "oturumlar").open("a") as leaders:
        leaders.write(f"{os.getpid()}\n")
    run(tabs, done)
    os._exit(0)


if __name__ == "__main__":
    main()
