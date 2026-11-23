"""A stand-in for GNOME Terminal 3.52 (gnome-terminal 3.52.0-1ubuntu2, Ubuntu 24.04) in the tests of sim-baslat and
sim-kapat; it opens no window.

A small shell script named gnome-terminal runs it (sahte_terminal.py gnome-terminal <arguments>). As the real one, it is
a client and a server. The client reads its arguments as GNOME Terminal's client reads them (src/terminal-options.cc
and src/terminal.cc of the tag 3.52.0; the options sim-baslat may use) and asks the server for the tabs; it returns
once they run. The server (gnome-terminal-server; the first client starts it, as D-Bus would, and it ends with its last
tab) holds the windows and runs the command of each tab in a terminal of its own: a pseudo terminal, as the real
terminal makes, so that Ctrl+C, job control and the title work as there. A tab closes when its command ends (as GNOME
Terminal does by default).

As GNOME Terminal 3.52:
  --window                 a new window with a tab
  --tab                    a tab: the first of a call goes into the window of the tab GNOME_TERMINAL_SCREEN names, if
                           GNOME_TERMINAL_SERVICE names the server too (factory_proxy_new: without it the tab is not
                           used), else into a new window; the next ones into the window of the one before
  -t, --title=TITLE        the title of the last tab before it, else of every tab
  -p, --print-environment  GNOME_TERMINAL_SERVICE=<the server>, then GNOME_TERMINAL_SCREEN=<the tab> for each tab
  --load-config=FILE       the windows and tabs of the file (read with GLib, as GNOME Terminal)
  -- COMMAND ...           the command of every tab that has none of its own; else the user's shell
  Any other option the stand-in does not play: it stops, naming it. A GNOME_TERMINAL_SERVICE of another server:
  "Failed to use specified server", and GNOME_TERMINAL_SCREEN is not used. A tab that cannot be made (its window's
  tab is gone): "Error creating terminal", and the client ends with 0 all the same. The tab's command gets the
  client's environment and folder, and GNOME_TERMINAL_SERVICE and GNOME_TERMINAL_SCREEN of its own tab.
  The unset --wait, the fault sim-baslat met (Adım 35): initial_tab_new does not set the --wait of a tab; only
  add_new_window does (apply_tab_defaults), for the tab of a --window and the first tab of a call. The tabs of a
  --load-config file and every --tab after the first tab of a call keep what was in that memory, which in the tests on
  Ubuntu 24.04 was never 0 (5 runs each with 1, 2 and 4 tabs). With more than one of them the real client stops:
  "Failed to parse arguments: Can only use --wait once"; so does this one. With one, the real client may or may not
  wait for that tab to end; this one stops, naming it.

It writes into the folder in SAHTE_TERMINAL:
  cagrilar.jsonl   a line for each call of the client: the name, the arguments and the variables of the environment
                   sim-baslat sets or reads
  gnome-terminal.json   the tabs the server opened: their window, title, command, tab (screen), and whether each is
                   the open tab of its window
  <TITLE>.ekran    what the terminal of the tab showed, as it came
  sekmeler.json    the pid of each tab's first process (the leader of the tab's session)
  sunucu           the pid of the server, which holds the tabs' terminals: killed, the window breaks down (as a
                   terminal that crashes), and the tabs get SIGHUP from the system
  sunucu.sock      where the clients reach the server (its name on D-Bus); sunucu.hata: what stopped it, if anything
  oturumlar        the pid of each server and those of its tabs' first processes, a line each: what a test ends at its
                   end
and reads the named pipe yaz: lines of JSON ["<TITLE>", "<text>"], typed into that tab ("\\u0003" is Ctrl+C).
"""

import fcntl
import json
import os
import pty
import select
import socket
import struct
import sys
import termios
import time
import traceback
import uuid
from contextlib import suppress
from pathlib import Path

FOLDER = Path(os.environ["SAHTE_TERMINAL"])
SOCKET = "sunucu.sock"  # in FOLDER, the folder of the client and the server: a whole path may be too long for a socket
SEEN = ["SIM_PENCERE_KLASOR", "GNOME_TERMINAL_SERVICE", "GNOME_TERMINAL_SCREEN", "SHELL"]
OWN = ["GNOME_TERMINAL_SERVICE", "GNOME_TERMINAL_SCREEN"]  # set by the server for each tab, not handed on
ROWS, COLUMNS = 30, 120
FIRST_CALL = 10  # [s] how long a new server waits for a tab before it ends

Tab = dict[str, object]
Window = dict[str, object]


class ParseError(Exception):
    """The real client stops: "Failed to parse arguments: <this>"."""


class NotPlayedError(Exception):
    """What the real client does is not known (it depends on memory it leaves unset): the stand-in stops."""


def new_tab(wait: bool | None, active: bool = False) -> Tab:
    """A tab of the arguments; wait None: unset (initial_tab_new without apply_tab_defaults)."""
    return {"title": None, "argv": None, "wait": wait, "active": active}


def config_windows(path: str) -> list[Window]:
    """The windows of a --load-config file, read with GLib as terminal_options_merge_config reads them: each Command
    unescaped (g_strcompress) and split as a shell would (g_shell_parse_argv). Each tab's --wait is left unset."""
    from gi.repository import GLib

    def value(group: str, key: str, read: str = "get_string") -> object:
        """The value of the key, or None if the file has none (GLib.KeyFile in Python has no has_key)."""
        try:
            return getattr(keys, read)(group, key)
        except GLib.Error:
            return None

    keys = GLib.KeyFile()
    keys.load_from_file(path, GLib.KeyFileFlags.NONE)
    if not keys.has_group("GNOME Terminal Configuration"):
        raise ParseError("Not a valid terminal config file.")
    windows: list[Window] = []
    for window in value("GNOME Terminal Configuration", "Windows", "get_string_list") or []:
        names = value(window, "Terminals", "get_string_list")
        if names is None:
            continue  # no tabs in this window
        tabs = []
        for name in names:
            tab = new_tab(None, active=name == value(window, "ActiveTerminal"))
            tab["title"] = value(name, "Title")
            if (command := value(name, "Command")) is not None:
                tab["argv"] = GLib.shell_parse_argv(GLib.strcompress(command))[1]
            tabs.append(tab)
        windows.append({"implicit": False, "tabs": tabs})
    return windows


def parse(arguments: list[str]) -> tuple[list[Window], bool]:
    """The windows and tabs the arguments ask for, as terminal_options_parse makes them, and whether
    --print-environment was given."""
    command: list[str] | None = None
    if "--" in arguments:
        cut = arguments.index("--")
        arguments, command = arguments[:cut], arguments[cut + 1 :]
    windows: list[Window] = []
    title: str | None = None  # of the tabs without their own (default_title)
    print_environment = False

    def new_window(implicit: bool) -> None:
        """add_new_window: its tab has the defaults (no --wait); "implicit", a --tab first: the tab goes into the window
        of GNOME_TERMINAL_SCREEN and becomes the open one."""
        implicit = implicit and not windows
        windows.append({"implicit": implicit, "tabs": [new_tab(False, active=implicit)]})

    words = iter(arguments)
    for word in words:
        name, equals, value = word.partition("=")
        if word == "--window":
            new_window(implicit=False)
        elif word == "--tab":
            if windows:
                windows[-1]["tabs"].append(new_tab(None))
            else:
                new_window(implicit=True)
        elif word in ("--title", "-t") or name == "--title":
            if not equals:
                value = next(words, None)
                if value is None:
                    raise ParseError(f"Missing argument for {word}")
            if windows:
                windows[-1]["tabs"][-1]["title"] = value
            else:
                title = value
        elif word in ("--print-environment", "-p"):
            print_environment = True
        elif name == "--load-config":
            windows.extend(config_windows(value if equals else next(words, "")))
        else:
            raise NotPlayedError(f"{word} taklit edilmiyor")
    unset = [tab for window in windows for tab in window["tabs"] if tab["wait"] is None]
    if len(unset) > 1:
        raise ParseError("Can only use --wait once")
    if unset:
        raise NotPlayedError(
            "bu çağrıda --wait'i ilklenmemiş bir sekme var (--load-config'ten ya da aynı çağrıdaki ikinci sekme); "
            "gerçek GNOME Terminal 3.52 o sekmenin kapanmasını bekleyebilir de beklemeyebilir de"
        )
    if not windows:
        new_window(implicit=False)  # terminal_options_ensure_window, with the default new-terminal-mode: window
    for window in windows:
        for tab in window["tabs"]:
            tab["title"] = tab["title"] or title
            tab["argv"] = tab["argv"] or command
    return windows, print_environment


class Server:
    """gnome-terminal-server: the windows, their tabs, and what the tabs show and are typed."""

    def __init__(self) -> None:
        self.name = f":1.{os.getpid()}"  # a unique name on D-Bus
        self.tabs: list[Tab] = []  # every tab it opened, in order
        self.open: dict[int, Tab] = {}  # the open tabs, by the terminal (master) of each
        self.screens: dict[str, Tab] = {}  # the open tabs, by their D-Bus path (GNOME_TERMINAL_SCREEN)
        self.active: dict[int, str] = {}  # the open tab of each window
        self.windows = 0

    def answer(self, request: dict) -> dict:
        """Makes the tabs of a call (terminal_factory_impl_create_instance, src/terminal-gdbus.cc) and says what the
        client prints."""
        said: list[str] = []
        parent = None  # the tab of GNOME_TERMINAL_SCREEN, used only with this server named in GNOME_TERMINAL_SERVICE
        if request["service"] is not None:
            if request["service"] == self.name:
                parent = request["screen"]
            else:
                said += [
                    f"Failed to use specified server: The name {request['service']} was not provided by any "
                    ".service files",
                    "Falling back to default server.",
                ]
        screens = []
        for window in request["windows"]:
            previous = parent if window["implicit"] else None
            for tab in window["tabs"]:
                gone = next(
                    (path for path in (parent, previous) if path is not None and path not in self.screens), None
                )
                if gone is not None:
                    said.append(f"Error creating terminal: Failed to get screen from object path {gone}")
                    continue
                if previous is None:
                    self.windows += 1
                    number = self.windows
                else:
                    number = self.screens[previous]["window"]
                previous = self.start(number, tab, request)
                screens.append(previous)
        return {"service": self.name, "said": said, "screens": screens}

    def start(self, window: int, tab: Tab, request: dict) -> str:
        """Runs the tab's command in a new pseudo terminal: it leads a session of its own, the terminal is its. The
        command starts once the tab is written down. Returns the tab's path."""
        path = f"/org/gnome/Terminal/screen/{uuid.uuid4().hex}"
        argv = tab["argv"] or [request["environ"].get("SHELL", "/bin/sh")]
        environment = {
            **request["environ"],
            "TERM": "xterm-256color",
            "COLORTERM": "truecolor",
            "GNOME_TERMINAL_SERVICE": self.name,
            "GNOME_TERMINAL_SCREEN": path,
        }
        go, written = os.pipe()
        pid, master = pty.fork()
        if pid == 0:
            try:
                os.close(written)
                os.read(go, 1)
                os.chdir(request["folder"])
                os.execvpe(argv[0], argv, environment)
            finally:
                os._exit(127)
        os.close(go)
        os.set_inheritable(master, False)  # as VTE's: the commands of the next tabs do not keep this terminal open
        fcntl.ioctl(master, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLUMNS, 0, 0))
        title = tab["title"] or f"sekme-{len(self.tabs) + 1}"
        made = {"window": window, "title": title, "argv": argv, "screen": path, "pid": pid, "master": master}
        made["ekran"] = (FOLDER / f"{title}.ekran").open("ab", buffering=0)
        self.tabs.append(made)
        self.open[master] = made
        self.screens[path] = made
        if tab["active"] or window not in self.active:
            self.active[window] = path
        self.write_down()
        with (FOLDER / "oturumlar").open("a") as leaders:
            leaders.write(f"{pid}\n")
        os.write(written, b".")
        os.close(written)
        return path

    def write_down(self) -> None:
        tabs = [
            {key: tab[key] for key in ("window", "title", "argv", "screen")}
            | {"active": self.active.get(tab["window"]) == tab["screen"]}
            for tab in self.tabs
        ]
        (FOLDER / "gnome-terminal.json").write_text(json.dumps(tabs, ensure_ascii=False, indent=1))
        leaders = {tab["title"]: tab["pid"] for tab in self.tabs}
        (FOLDER / "sekmeler.json").write_text(json.dumps(leaders, ensure_ascii=False))

    def show(self, master: int) -> None:
        """What the tab's command wrote, onto its screen."""
        try:
            data = os.read(master, 65536)
        except OSError:  # EIO: nothing has the tab's terminal open any more
            data = b""
        self.open[master]["ekran"].write(data)

    def close_ended(self) -> None:
        """A tab closes when its command (the session's leader) ends, as the real terminals do: the terminal goes,
        and what still runs in it gets SIGHUP."""
        for master, tab in list(self.open.items()):
            if os.waitpid(tab["pid"], os.WNOHANG)[0]:
                while select.select([master], [], [], 0)[0]:
                    try:
                        data = os.read(master, 65536)
                    except OSError:
                        break
                    if not data:
                        break
                    tab["ekran"].write(data)
                os.close(master)
                del self.open[master]
                del self.screens[tab["screen"]]

    def type(self, line: bytes) -> None:
        title, text = json.loads(line)
        tab = next(tab for tab in reversed(self.open.values()) if tab["title"] == title)
        os.write(tab["master"], text.encode())


def serve(listener: socket.socket, started: int) -> None:
    """The server's work, until its last tab has closed (or, with none yet, FIRST_CALL seconds have gone by)."""
    server = Server()
    os.close(started)  # the client may call
    typed = FOLDER / "yaz"
    if not typed.exists():
        os.mkfifo(typed)
    pipe = os.open(typed, os.O_RDWR | os.O_NONBLOCK)  # also a writer: it never reads an end
    lines = b""
    end = time.monotonic() + FIRST_CALL
    while server.open or (not server.tabs and time.monotonic() < end):
        ready, _, _ = select.select([listener, pipe, *server.open], [], [], 0.1)
        for source in ready:
            if source is listener:
                call, _ = listener.accept()
                with call:
                    # only the user's own clients (the socket's folder is the user's, as a session bus is)
                    _, uid, _ = struct.unpack("3i", call.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                    if uid == os.getuid():
                        call.settimeout(5)
                        request = json.loads(call.makefile("rb").readline())
                        call.sendall(json.dumps(server.answer(request)).encode() + b"\n")
            elif source == pipe:
                lines += os.read(pipe, 65536)
                *whole, lines = lines.split(b"\n")
                for line in whole:
                    server.type(line)
            else:
                server.show(source)
        server.close_ended()


def start_server() -> None:
    """Starts a server (as D-Bus starts gnome-terminal-server when a client calls it): a process of its own, in a
    session of its own, the child of no terminal. Returns when it listens."""
    started, done = os.pipe()
    if os.fork():
        os.close(done)
        os.read(started, 1)
        os.close(started)
        return
    try:
        os.close(started)
        os.setsid()
        null = os.open(os.devnull, os.O_RDWR)
        for stream in (0, 1, 2):
            os.dup2(null, stream)
        with suppress(FileNotFoundError):
            os.unlink(SOCKET)  # of a server that is gone (the client could not reach it)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
            listener.bind(SOCKET)
            listener.listen(8)
            mine = os.stat(SOCKET).st_ino
            (FOLDER / "sunucu").write_text(f"{os.getpid()}\n")
            with (FOLDER / "oturumlar").open("a") as leaders:
                leaders.write(f"{os.getpid()}\n")
            serve(listener, done)
            if os.stat(SOCKET).st_ino == mine:
                os.unlink(SOCKET)  # the next client starts a new server
    except BaseException:
        (FOLDER / "sunucu.hata").write_text(traceback.format_exc())
    finally:
        os._exit(0)


def ask(request: dict) -> dict:
    """The answer of the server that runs, else of one started for this call."""
    for _ in range(3):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as call:
                call.connect(SOCKET)
                call.sendall(json.dumps(request).encode() + b"\n")
                line = call.makefile("rb").readline()
            if line:
                return json.loads(line)
        except (FileNotFoundError, ConnectionRefusedError, ConnectionResetError, BrokenPipeError):
            pass
        start_server()
    raise RuntimeError("sahte gnome-terminal: sunucuya ulaşılamadı")


def say(text: str) -> None:
    """A line of the client on stderr, as terminal_printerr writes it."""
    sys.stderr.write(f"# {text}\n")


def main() -> int:
    name, arguments = sys.argv[1], sys.argv[2:]
    with (FOLDER / "cagrilar.jsonl").open("a") as calls:
        environment = {key: os.environ[key] for key in SEEN if key in os.environ}
        calls.write(json.dumps({"name": name, "arguments": arguments, "environment": environment}) + "\n")
    assert name == "gnome-terminal", name
    try:
        windows, print_environment = parse(arguments)
    except ParseError as error:
        say(f"Failed to parse arguments: {error}")
        return 1
    except NotPlayedError as error:
        say(f"sahte gnome-terminal: {error}")
        return 1
    request = {
        "service": os.environ.get("GNOME_TERMINAL_SERVICE"),
        "screen": os.environ.get("GNOME_TERMINAL_SCREEN"),
        "windows": windows,
        "environ": {key: value for key, value in os.environ.items() if key not in OWN},
        "folder": os.getcwd(),
    }
    os.chdir(FOLDER)
    answer = ask(request)
    for line in answer["said"]:
        say(line)
    if print_environment:
        print(f"GNOME_TERMINAL_SERVICE={answer['service']}")
        for screen in answer["screens"]:
            print(f"GNOME_TERMINAL_SCREEN={screen}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
