#!/usr/bin/env python3
"""The set-up check: sim_kur --denetle (= bash tez/sim/kur.sh --denetle; m06 spec requirement 15). Looks at what
kur.sh sets up and says, in Turkish, what is right, what is wrong and what to do about it:

    - the PX4 build and the make targets of the worlds;
    - the links kur.sh puts into PX4 (worlds, models, airframes, the .post file): do they show THIS repository;
    - the Gazebo plugins: built, linked, newer than their source;
    - the short commands in ~/.local/bin: there, and showing the main clone of this repository (on 27.11 they showed
      a git worktree and nobody saw it), ~/.local/bin on the PATH, no other program of the same name before them;
    - the Python environment .venv-tez: there, with the versions pinned in tez/env (and the two of VERSIONS.md
      that come from Ubuntu's packages);
    - the Gazebo session log ~/.gz/sim/log (the world duz_alan records every session, ~19 MB a sim minute in
      flight) and the free space of its disk.

It changes nothing: it writes, deletes, links, builds and installs nothing; it only reads (git and the version
question to the Python of .venv-tez). The commands it suggests are for the user to run. Exit code 1 if something
is an error (HATA), else 0. --json gives the same as one JSON object (the interface's Help -> "Kurulum denetimi"
reads it; m06 spec, Varsayımlar). Only the standard library: it runs with the system's python3 even when nothing
else is set up.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent  # tez/sim
GAZEBO_LIMIT_MB = 2000.0  # the session log above this is a warning: ~1 h 45 min of flight at ~19 MB a sim minute
FREE_LIMIT = 10e9  # [bytes] less free space than this on the disk of the session log is a warning
# The two Python packages of tez/env/VERSIONS.md that come from Ubuntu's packages, not from a pip file
# (test_kurulum_denetimi.py checks that VERSIONS.md names these versions)
APT_PINS = {"PyYAML": "6.0.1", "PyGObject": "3.48.2"}
PIN_FILES = ("analiz-requirements.txt", "requirements-lock.txt")  # in tez/env: name==version lines
# Asked of the Python of .venv-tez: the installed version of every name in argv[1] (a JSON list), or null
VERSIONS = """
import importlib.metadata as m, json, sys
out = {}
for name in json.loads(sys.argv[1]):
    try:
        out[name] = m.version(name)
    except m.PackageNotFoundError:
        out[name] = None
print(json.dumps(out))
"""
STATUSES = ("ok", "warning", "error")
MARKS = {"ok": "✓", "warning": "uyarı", "error": "HATA"}
GROUPS = {
    "px4": "PX4 derlemesi",
    "baglar": "PX4'e bağlananlar (kur.sh)",
    "eklentiler": "Gazebo eklentileri",
    "kisa_komutlar": "Kısa komutlar (~/.local/bin)",
    "python": "Python ortamı",
    "gazebo_kaydi": "Gazebo oturum kaydı ve disk",
}


@dataclass
class Check:
    """One line of the check: its group (GROUPS), a name the interface can keep, ok / warning / error, the Turkish
    text, what to do (Turkish lines and commands) and the numbers and paths behind it."""

    group: str
    name: str
    status: str
    text: str
    fix: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)


def tilde(path: Path | str, home: Path) -> str:
    """A path as the user types it: ~ for the home folder."""
    text = str(path)
    return "~" + text[len(str(home)) :] if text == str(home) or text.startswith(f"{home}/") else text


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else ""


@dataclass
class Repo:
    path: Path  # the repository (or worktree) of this script
    main: Path  # its main clone: the same, unless path is a git worktree
    branch: str
    commit: str

    @property
    def worktree(self) -> bool:
        return self.main != self.path


def find_repo(here: Path = HERE) -> Repo:
    path = Path(git(here, "rev-parse", "--show-toplevel") or here.parents[1]).resolve()
    common = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    own = git(path, "rev-parse", "--path-format=absolute", "--git-dir")
    main = Path(common).resolve().parent if common and own and Path(common) != Path(own) else path
    return Repo(
        path, main, git(path, "branch", "--show-current") or "(dal yok)", git(path, "rev-parse", "--short", "HEAD")
    )


def rerun(repo: Repo, home: Path) -> str:
    """The command that runs kur.sh of this repository again: sim_kur if that short command is this repository's,
    else kur.sh by its long path."""
    own = repo.path / "tez" / "sim" / "komutlar" / "sim_kur"
    link = home / ".local" / "bin" / "sim_kur"
    try:
        if link.resolve(strict=True) == own.resolve():
            return "sim_kur"
    except OSError:
        pass
    return f"bash {tilde(repo.path, home)}/tez/sim/kur.sh"


# --- PX4 ------------------------------------------------------------------------------------------------------------


def make_targets(repo: Repo) -> list[str]:
    """The make targets kur.sh makes: gz_<model>_<world> for every airframe of ours (the part of its name after
    _gz_) and every world of ours."""
    models = sorted(
        path.name.split("_gz_", 1)[1]
        for path in (repo.path / "tez" / "sim" / "airframes").glob("*_gz_*")
        if "." not in path.name
    )
    worlds = sorted(path.stem for path in (repo.path / "tez" / "sim" / "worlds").glob("*.sdf"))
    return [f"gz_{model}_{world}" for model in models for world in worlds]


def check_px4(repo: Repo, home: Path) -> list[Check]:
    build = repo.path / "build" / "px4_sitl_default"
    if not (build / "CMakeCache.txt").is_file() or not (build / "bin" / "px4").exists():
        return [
            Check(
                "px4",
                "px4_derlemesi",
                "error",
                f"PX4 derlenmemiş ({tilde(build, home)} yok ya da eksik): sim açılmaz, kur.sh çalışmaz.",
                ["Deponun kökünde PX4'ü bir kez derle, sonra kur.sh'ı çalıştır:", f"cd {tilde(repo.path, home)}",
                 "make px4_sitl", f"bash {tilde(repo.path, home)}/tez/sim/kur.sh"],
                {"build": str(build)},
            )
        ]  # fmt: skip
    out = [Check("px4", "px4_derlemesi", "ok", f"PX4 derlenmiş ({tilde(build, home)})", details={"build": str(build)})]
    ninja = build / "build.ninja"
    text = ninja.read_text(errors="replace") if ninja.is_file() else ""
    wanted = make_targets(repo)
    missing = [target for target in wanted if f"build {target}:" not in text]
    if missing:
        out.append(
            Check(
                "px4",
                "make_hedefleri",
                "warning",
                f"make hedefi yok: {', '.join(missing)}. kur.sh'ın son adımı (PX4 derleme ayarının yenilenmesi) "
                "çalışmamış ya da dünya sonradan eklendi.",
                ["kur.sh'ı yeniden çalıştır:", rerun(repo, home)],
                {"missing": missing},
            )
        )
    else:
        out.append(Check("px4", "make_hedefleri", "ok", f"make hedefleri: {', '.join(wanted) or 'yok'}",
                         details={"targets": wanted}))  # fmt: skip
    return out


# --- The links of kur.sh --------------------------------------------------------------------------------------------


def link_check(group: str, name: str, at: Path, ours: Path, repo: Repo, home: Path, must: bool = True) -> Check:
    """Does the entry at (a link kur.sh made) show ours? must: False for a place where there must be no link to ours
    (a .post file next to PX4's own airframes)."""
    details: dict[str, Any] = {"at": str(at), "ours": str(ours)}
    fix = ["kur.sh'ı yeniden çalıştır:", rerun(repo, home)]
    if not must:
        if at.is_symlink() or at.exists():
            return Check(group, name, "error", f"{name}: {tilde(at, home)} olmamalı (gz köprüsünün CMake'i ondan "
                         "sahte make hedefleri üretir; kur.sh onu yalnız derlemenin airframe klasörüne bağlar).",
                         ["Sil (yalnız bu bağlantıyı):", f"rm {tilde(at, home)}"], details)  # fmt: skip
        return Check(group, name, "ok", f"{name}: yalnız derlemenin airframe klasöründe", details=details)
    if at.is_symlink():
        shows = Path(os.path.realpath(at))
        details["shows"] = str(shows)
        if not at.exists():
            return Check(group, name, "error", f"{name}: kırık bağlantı ({tilde(at, home)} → {os.readlink(at)})", fix,
                         details)  # fmt: skip
        if shows != ours.resolve():
            return Check(group, name, "error", f"{name}: başka bir yeri gösteriyor ({tilde(shows, home)}); sim bu "
                         "deponun değil oranın dosyasını kullanır.", fix, details)  # fmt: skip
        return Check(group, name, "ok", f"{name}: bu depoyu gösteriyor", details=details)
    if at.exists():
        return Check(group, name, "warning", f"{name}: PX4'te bu adla gerçek bir dosya var ({tilde(at, home)}); "
                     "kur.sh ona dokunmaz (ATLANDI), sim PX4'ünkini kullanır.",
                     ["Bu dosya kimin? PX4'ün kendi dosyasıysa bizimkinin adını değiştir; değilse onu silip:",
                      rerun(repo, home)], details)  # fmt: skip
    return Check(group, name, "error", f"{name}: PX4'e tanıtılmamış ({tilde(at, home)} yok)", fix, details)


def check_links(repo: Repo, home: Path) -> list[Check]:
    sim = repo.path / "tez" / "sim"
    gz = repo.path / "Tools" / "simulation" / "gz"
    romfs = repo.path / "ROMFS" / "px4fmu_common" / "init.d-posix" / "airframes"
    build = repo.path / "build" / "px4_sitl_default" / "etc" / "init.d-posix" / "airframes"
    out = []
    for world in sorted((sim / "worlds").glob("*.sdf")):
        out.append(link_check("baglar", f"dünya {world.name}", gz / "worlds" / world.name, world, repo, home))
    for model in sorted(path for path in (sim / "models").iterdir() if path.is_dir()):
        out.append(link_check("baglar", f"model {model.name}", gz / "models" / model.name, model, repo, home))
    for airframe in sorted((sim / "airframes").iterdir()):
        name = f"airframe {airframe.name}"
        if "." in airframe.name:  # <airframe>.post: only where PX4 looks for it when it starts
            entry = link_check("baglar", name, build / airframe.name, airframe, repo, home)
            wrong = link_check("baglar", name, romfs / airframe.name, airframe, repo, home, must=False)
            out.append(wrong if wrong.status != "ok" else entry)
            continue
        entry = link_check("baglar", name, romfs / airframe.name, airframe, repo, home)
        if entry.status == "ok":
            entry = link_check("baglar", name, build / airframe.name, airframe, repo, home)
        out.append(entry)
    return out


def check_plugins(repo: Repo, home: Path) -> list[Check]:
    px4_plugins = repo.path / "build" / "px4_sitl_default" / "src" / "modules" / "simulation" / "gz_plugins"
    out = []
    for plugin in sorted(path for path in (repo.path / "tez" / "sim" / "plugins").iterdir() if path.is_dir()):
        name = f"eklenti {plugin.name}"
        fix = ["kur.sh eklentiyi derler ve bağlar:", rerun(repo, home)]
        libraries = sorted((repo.path / "build" / "tez_sim_plugins" / plugin.name).glob("lib*.so"))
        if not libraries:
            out.append(
                Check("eklentiler", name, "error", f"{name} derlenmemiş: sim insansız ya da hatayla açılır.", fix)
            )
            continue
        problem = None
        for library in libraries:
            entry = link_check("eklentiler", name, px4_plugins / library.name, library, repo, home)
            if entry.status != "ok":
                problem = entry
        if problem:
            out.append(problem)
            continue
        sources = [path for path in plugin.rglob("*") if path.is_file()]
        newest = max(sources, key=lambda path: path.stat().st_mtime) if sources else None
        built = min(library.stat().st_mtime for library in libraries)
        details = {"libraries": [str(library) for library in libraries], "newest_source": str(newest)}
        if newest and newest.stat().st_mtime > built:
            out.append(Check("eklentiler", name, "warning", f"{name} kaynaktan eski: {newest.name} derlemeden sonra "
                             "değişti; sim eklentinin eski hâliyle açılır.", fix, details))  # fmt: skip
        else:
            out.append(Check("eklentiler", name, "ok", f"{name} derli ve kaynaktan yeni", details=details))
    return out


# --- The short commands ---------------------------------------------------------------------------------------------


def repository_of(command: Path) -> Path | None:
    """The repository a short command belongs to: <repo>/tez/sim/komutlar/<name>."""
    parts = command.parts
    if len(parts) >= 5 and parts[-4:-1] == ("tez", "sim", "komutlar"):
        return Path(*parts[:-4])
    return None


def check_commands(repo: Repo, home: Path, path_variable: str) -> list[Check]:
    bin_folder = home / ".local" / "bin"
    names = sorted(path.name for path in (repo.path / "tez" / "sim" / "komutlar").iterdir())
    missing, broken, not_links, right = [], [], [], []
    only_here = []  # a worktree's commands that its main clone has not (yet): no short command can show them
    elsewhere: dict[str, str] = {}
    for name in names:
        entry = bin_folder / name
        if entry.is_symlink() and not entry.exists():
            broken.append(name)
        elif entry.is_symlink():
            shows = repository_of(Path(os.path.realpath(entry)))
            if shows is not None and shows.resolve() == repo.main:
                right.append(name)
            else:
                elsewhere[name] = str(shows or os.path.realpath(entry))
        elif entry.exists():
            not_links.append(name)
        elif repo.worktree and not (repo.main / "tez" / "sim" / "komutlar" / name).exists():
            only_here.append(name)
        else:
            missing.append(name)
    details = {"main": str(repo.main), "missing": missing, "broken": broken, "not_links": not_links,
               "elsewhere": elsewhere, "right": right, "only_here": only_here}  # fmt: skip
    main_kur = f"bash {tilde(repo.main, home)}/tez/sim/kur.sh"
    problems = []
    fix: list[str] = []
    status = "ok"
    if missing or broken:
        status = "error"
        if missing:
            problems.append(f"yok: {', '.join(missing)}")
        if broken:
            problems.append(f"kırık bağlantı (gösterdiği dosya yok): {', '.join(broken)}")
        if not elsewhere:  # else the fix of those (below) sets these up too
            fix += [
                "kur.sh onları kurar (kırık bağlantıları da siler):",
                rerun(repo, home) if not repo.worktree else main_kur,
            ]
    if only_here:
        status = "warning" if status == "ok" else status
        problems.append(f"bu dalda olup asıl klonda olmayan: {', '.join(only_here)}; kısa komutu yok (asıl dal bu "
                        "dalı alınca olur), uzun yoluyla çalışır")  # fmt: skip
        fix += ["Bu dalın komutunu uzun yoluyla çalıştır:"]
        fix += [f"bash {tilde(repo.path, home)}/tez/sim/komutlar/{name}" for name in only_here]
    if not_links:
        status = "warning" if status == "ok" else status
        problems.append(f"aynı adlı başka bir dosya var, kur.sh dokunmaz: {', '.join(not_links)}")
    if elsewhere:
        status = "warning" if status == "ok" else status
        places = sorted(set(elsewhere.values()))
        worktree = repo.worktree and str(repo.path) in places
        kind = (
            "bir worktree'yi" if worktree or any(is_worktree(Path(place)) for place in places) else "başka bir klasörü"
        )
        where = ", ".join(tilde(place, home) for place in places)
        problems.append(f"{len(elsewhere)} kısa komut {kind} gösteriyor: {where}; asıl klon {tilde(repo.main, home)}. "
                        "Kısa komutlar orada ne varsa onu çalıştırır")  # fmt: skip
        fix[:0] = [
            "Kısa komutların bağlantılarını sil (yalnız onları), sonra asıl klonun kur.sh'ı hepsini yeniden kurar:",
            "find ~/.local/bin -lname '*/tez/sim/komutlar/*' -delete",
            main_kur,
        ]
    if status == "ok":
        text = f"{len(right)} kısa komut asıl klonu gösteriyor ({tilde(repo.main, home)})"
    else:
        text = "; ".join(problems) + "."
    out = [Check("kisa_komutlar", "kisa_komutlar", status, text, fix, details)]
    # The PATH: Ubuntu's ~/.profile puts ~/.local/bin on it at login, if it is there then
    folders = [Path(folder) for folder in path_variable.split(":") if folder]
    if bin_folder not in folders:
        out.append(Check("kisa_komutlar", "kisa_komutlar_path", "warning", f"{tilde(bin_folder, home)} PATH'te "
                         "değil: kısa komutlar bu terminalde bulunmaz.",
                         ["Oturumu kapatıp aç (Ubuntu ~/.profile ekler) ya da yalnız bu terminal için:",
                          "source ~/.profile"]))  # fmt: skip
        return out
    shadowed = {}
    for name in right:
        found = shutil.which(name, path=path_variable)
        if found and Path(found) != bin_folder / name:
            shadowed[name] = found
    if shadowed:
        out.append(Check("kisa_komutlar", "kisa_komutlar_path", "warning", "; ".join(
            f"{name}: önce {tilde(found, home)} çalışır" for name, found in sorted(shadowed.items())) + ".",
            ["PATH'te ~/.local/bin'den önce gelen klasördeki aynı adlı programı kaldır ya da adını değiştir."],
            {"shadowed": shadowed}))  # fmt: skip
    else:
        out.append(Check("kisa_komutlar", "kisa_komutlar_path", "ok", f"{tilde(bin_folder, home)} PATH'te; önünde "
                         "aynı adlı başka program yok"))  # fmt: skip
    return out


def is_worktree(path: Path) -> bool:
    """A git worktree (not the main clone): its .git is a file, not a folder."""
    return (path / ".git").is_file()


# --- Python ---------------------------------------------------------------------------------------------------------


def pins(repo: Repo) -> dict[str, tuple[str, str]]:
    """name -> (version, file it is pinned in): the == lines of tez/env's pip files and the apt packages."""
    out: dict[str, tuple[str, str]] = {}
    for file in PIN_FILES:
        path = repo.path / "tez" / "env" / file
        for line in path.read_text().splitlines() if path.is_file() else []:
            line = line.split("#", 1)[0].strip()
            if "==" in line:
                name, version = (part.strip() for part in line.split("==", 1))
                out[name] = (version, file)
    for name, version in APT_PINS.items():
        out[name] = (version, "VERSIONS.md (Ubuntu paketi)")
    return out


def check_python(repo: Repo, home: Path) -> list[Check]:
    venv = home / "Desktop" / "Projects" / "Auto-Follow" / ".venv-tez"
    python = venv / "bin" / "python"
    make = [
        'tez/env/VERSIONS.md\'deki "Laptop analiz/araç Python ortamı" adımı:',
        f"python3 -m venv --system-site-packages {tilde(venv, home)}",
        f"cd {tilde(repo.path, home)}",
        f"{tilde(venv, home)}/bin/pip install -r tez/env/analiz-requirements.txt",
    ]
    if not os.access(python, os.X_OK):
        return [Check("python", "venv_tez", "warning", f".venv-tez yok ({tilde(venv, home)}): testler, sim_kare, "
                      "sim_kayit, sim_ozet ve sim_karsilastir sistemin python3'üyle çalışmaya çalışır.", make,
                      {"venv": str(venv)})]  # fmt: skip
    wanted = pins(repo)
    done = subprocess.run([str(python), "-B", "-c", VERSIONS, json.dumps(sorted(wanted))], capture_output=True,
                          text=True, timeout=60)  # fmt: skip
    try:
        found = json.loads(done.stdout)
    except ValueError:
        return [Check("python", "venv_tez", "warning", f".venv-tez'in Python'u sürümleri söyleyemedi: "
                      f"{(done.stderr or done.stdout).strip()[-300:]}", make, {"venv": str(venv)})]  # fmt: skip
    wrong = {name: [version, found.get(name)] for name, (version, _) in wanted.items() if found.get(name) != version}
    details = {"venv": str(venv), "checked": len(wanted), "wrong": wrong}
    if not wrong:
        return [Check("python", "venv_tez", "ok", f".venv-tez: {len(wanted)} sabit sürüm tutuyor", details=details)]
    text = "; ".join(
        f"{name}: {version} bekleniyor, kurulu {now or 'değil'}" for name, (version, now) in sorted(wrong.items())
    )
    files = sorted({wanted[name][1] for name in wrong})
    fix = [f"cd {tilde(repo.path, home)}"]
    if "analiz-requirements.txt" in files:
        fix.append(f"{tilde(venv, home)}/bin/pip install -r tez/env/analiz-requirements.txt")
    if "requirements-lock.txt" in files:
        fix.append("pip install --user --break-system-packages -r tez/env/requirements-lock.txt")
    if any(file.startswith("VERSIONS.md") for file in files):
        fix.append("Ubuntu paketleri: tez/env/VERSIONS.md'deki sürümleriyle (python3-yaml, python3-gi).")
    return [Check("python", "venv_tez", "warning", f".venv-tez: {text}.", fix, details)]


# --- The Gazebo session log -----------------------------------------------------------------------------------------


def check_gazebo_log(home: Path, limit_mb: float) -> list[Check]:
    log = home / ".gz" / "sim" / "log"
    sessions = sorted(path for path in log.iterdir() if path.is_dir()) if log.is_dir() else []
    total = shared = 0
    seen: set[tuple[int, int]] = set()
    for root, _, files in os.walk(log):
        for file in files:
            info = os.lstat(os.path.join(root, file))
            if (info.st_dev, info.st_ino) in seen:
                continue
            seen.add((info.st_dev, info.st_ino))
            total += info.st_size
            if info.st_nlink > 1:
                shared += info.st_size
    recorded = [path for path in sessions if (path / "state.tlog").is_file()]
    details = {"path": str(log), "sessions": len(sessions), "recorded": len(recorded), "bytes": total,
               "shared_bytes": shared,
               "oldest": sessions[0].name if sessions else None, "newest": sessions[-1].name if sessions else None,
               "limit_mb": limit_mb}  # fmt: skip
    where = tilde(log, home)
    if sessions:
        text = (f"Gazebo oturum kaydı {where}: {total / 1e6:.1f} MB, {len(sessions)} oturum, {len(recorded)}'inde "
                f"kayıt (state.tlog; öbürlerinde yalnız Gazebo'nun konsol yazıları) (en eski "
                f"{sessions[0].name[:10]}, en yeni {sessions[-1].name[:10]}); {shared / 1e6:.1f} MB'ı bir denemeyle "
                "paylaşılıyor (sim_kayit'in gazebo/state.tlog'u)")  # fmt: skip
    else:
        text = f"Gazebo oturum kaydı {where}: yok (henüz kaydedilen oturum yok)"
    text += ". Dünya duz_alan her sim açılışında yazar (LogRecord), uçuşta ~19 MB/sim-dk"
    out = []
    if total > limit_mb * 1e6:
        out.append(Check("gazebo_kaydi", "gazebo_kaydi", "warning", f"{text}; {limit_mb:g} MB'ı geçti. Hiçbir şey "
                         "silinmedi: silmek senin kararın.",
                         [f"Dosya gezgininde {where} klasörünü aç (gizli klasörler: Ctrl+H); klasör adları oturumun "
                          "tarihi ve saati. Gerekmeyen eski oturumları sil.",
                          "sim_kayit'in denemeleri oturumun kaydını kendi klasöründe tutar (gazebo/state.tlog, aynı "
                          "dosya): oturum klasörünü silmek denemeyi bozmaz, ama o kadar yer de açmaz."],
                         details))  # fmt: skip
    else:
        out.append(Check("gazebo_kaydi", "gazebo_kaydi", "ok", text, details=details))
    place = log if log.is_dir() else next(parent for parent in log.parents if parent.is_dir())
    usage = shutil.disk_usage(place)
    disk = {"path": str(place), "free_bytes": usage.free, "total_bytes": usage.total, "limit_bytes": FREE_LIMIT}
    if usage.free < FREE_LIMIT:
        out.append(Check("gazebo_kaydi", "disk", "warning", f"diskte {usage.free / 1e9:.1f} GB boş yer kaldı "
                         f"({FREE_LIMIT / 1e9:.0f} GB'tan az): sim, kayıtlar ve PX4'ün ULog'ları yazamayabilir.",
                         ["Yer aç: büyük klasörler için Disk Kullanım Çözümleyicisi (baobab); denemeler "
                          "~/auto-follow-kayitlar (eskiler ~/auto_follow_kayitlar), Gazebo oturumları "
                          "~/.gz/sim/log."], disk))  # fmt: skip
    else:
        out.append(Check("gazebo_kaydi", "disk", "ok", f"diskte {usage.free / 1e9:.1f} GB boş yer", details=disk))
    return out


# --- Running it -----------------------------------------------------------------------------------------------------


def run_checks(repo: Repo, home: Path, path_variable: str, gazebo_limit_mb: float) -> list[Check]:
    checks = check_px4(repo, home) + check_links(repo, home) + check_plugins(repo, home)
    checks += check_commands(repo, home, path_variable) + check_python(repo, home)
    checks += check_gazebo_log(home, gazebo_limit_mb)
    return checks


def counts(checks: Iterable[Check]) -> dict[str, int]:
    out = dict.fromkeys(STATUSES, 0)
    for entry in checks:
        out[entry.status] += 1
    return out


def report(repo: Repo, checks: list[Check]) -> dict[str, Any]:
    return {
        "surum": 1,
        "repo": {
            "path": str(repo.path),
            "branch": repo.branch,
            "commit": repo.commit,
            "worktree": repo.worktree,
            "main": str(repo.main),
        },  # fmt: skip
        "checks": [asdict(entry) for entry in checks],
        "counts": counts(checks),
    }


def lines(repo: Repo, checks: list[Check], home: Path) -> list[str]:
    out = [f"Kurulum denetimi: {tilde(repo.path, home)} (dal {repo.branch}, {repo.commit}); hiçbir şey değiştirilmez"]
    if repo.worktree:
        out.append(f"  bu bir git worktree'si; asıl klon: {tilde(repo.main, home)}")
    group = None
    for entry in checks:
        if entry.group != group:
            group = entry.group
            out.append(GROUPS[group])
        out.append(f"  {MARKS[entry.status]} {entry.text}")
        if entry.fix:
            out.append("      ne yapılmalı: " + entry.fix[0])
            out += [f"        {line}" for line in entry.fix[1:]]
    number = counts(checks)
    out.append(f"Özet: {number['ok']} ✓, {number['warning']} uyarı, {number['error']} HATA")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sim_kur --denetle",
        description="Kurulum denetimi: kur.sh'ın kurduğuna bakar (PX4 derlemesi, PX4'e bağlananlar, eklentiler, kısa "
        "komutlar, .venv-tez'in sürümleri, Gazebo oturum kaydı); hiçbir şeyi değiştirmez. HATA varsa çıkış kodu 1.",
    )
    parser.add_argument("--json", action="store_true", help="arayüz için tek JSON nesnesi")
    parser.add_argument(
        "--gazebo-esigi",
        type=float,
        default=GAZEBO_LIMIT_MB,
        metavar="MB",
        help=f"Gazebo oturum kaydı bundan büyükse uyarı (varsayılan {GAZEBO_LIMIT_MB:g} MB)",
    )
    arguments = parser.parse_args(argv)
    home = Path(os.environ.get("HOME") or Path.home())
    repo = find_repo()
    checks = run_checks(repo, home, os.environ.get("PATH", ""), arguments.gazebo_esigi)
    if arguments.json:
        print(json.dumps(report(repo, checks), ensure_ascii=False))
    else:
        print("\n".join(lines(repo, checks, home)))
    return 1 if any(entry.status == "error" for entry in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
