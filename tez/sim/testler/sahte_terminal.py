"""A stand-in for Terminator and GNOME Terminal in the tests of sim-baslat and sim-kapat; it opens no window.

A small shell script named terminator or gnome-terminal runs it (sahte_terminal.py <name> <arguments>). It reads the
configuration sim-baslat wrote, as the real terminal reads it, and runs the command of each pane or tab in a terminal
of its own: a pseudo terminal, as the real terminal makes, so that Ctrl+C, job control and the title work as there.
A tab closes when its command ends (as both terminals do by default), and the stand-in ends with its last tab.

It writes into the folder in SAHTE_TERMINAL:
  cagrilar.jsonl   a line for each call: the name, the arguments and the variables of the environment sim-baslat sets
  <name>.json      the panes or tabs it read: their title, command and place; which one is active
  <TITLE>.ekran    what the terminal of the tab showed, as it came
  sekmeler.json    the pid of each tab's first process (the leader of the tab's session), once all have started
  oturumlar        its own pid and those of its tabs' first processes, a line each, for every call: what a test
                   ends at its end, also when it called a terminal twice
and reads the named pipe yaz: lines of JSON ["<TITLE>", "<text>"], typed into that tab ("\\u0003" is Ctrl+C).

terminator stays until its panes have ended, as the real one does; gnome-terminal returns once its tabs run, as the
real client does (it hands them to its server), and the tabs go on in the background.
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


def read_configobj(text: str) -> dict:
    """The part of ConfigObj's format Terminator's configuration uses: [section], [[subsection]] ..., key = value,
    values in quotes, and lists with commas."""
    root: dict = {}
    stack = [root]
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            depth = len(line) - len(line.lstrip("["))
            del stack[depth:]
            stack.append(stack[-1].setdefault(line.strip("[]").strip(), {}))
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        elif "," in value:
            value = [part.strip() for part in value.split(",")]
        stack[-1][key.strip()] = value
    return root


def terminator_tabs(arguments: list[str]) -> list[Tab]:
    """The panes of the layout (-l) in the configuration (-g), each run as Terminator runs it: $SHELL -c <command>."""
    config = read_configobj(Path(arguments[arguments.index("-g") + 1]).read_text())
    layout = config["layouts"][arguments[arguments.index("-l") + 1]]
    (FOLDER / "terminator.json").write_text(json.dumps(layout, ensure_ascii=False, indent=1))
    window = next(part for part in layout.values() if part["type"] == "Window")
    shell = os.environ.get("SHELL", "/bin/sh")
    return [
        {
            "title": part["title"],
            "argv": [shell, "-c", part["command"]],
            "active": part.get("uuid") == window.get("last_active_term"),
        }
        for part in layout.values()
        if part["type"] == "Terminal"
    ]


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
    if name == "terminator":
        tabs = terminator_tabs(arguments)
        with (FOLDER / "oturumlar").open("a") as leaders:
            leaders.write(f"{os.getpid()}\n")
        run(tabs)
        return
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
    with (FOLDER / "oturumlar").open("a") as leaders:
        leaders.write(f"{os.getpid()}\n")
    run(tabs, done)
    os._exit(0)


if __name__ == "__main__":
    main()
