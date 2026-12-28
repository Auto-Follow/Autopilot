#!/usr/bin/env python3
"""Which graphics card the running simulation is drawn with, and whether that is the one meant.

    python3 tez/sim/ekran_karti.py [--json]

On 27.12.2026 the strong card of a laptop disappeared; the sim went on, on the weak one inside the processor, at 0.7
of real time, and nothing said so. sim_kayit writes the answer into deneme.yaml, the interface shows it in Durum.

The name is the one Gazebo itself logs (GL_RENDERER in ogre2.log): the card that draws, not the one asked for. The log
is read through the file the Gazebo process has open: another sim's log, or an old one, is never taken for this one's.
It only reads. Only the standard library: the interface runs it with the system's python3.
"""

import argparse
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path

LOG = "/ogre2.log"
GOOD, WEAK, SOFTWARE, UNKNOWN = "iyi", "zayif", "yazilim", "bilinmiyor"
SOFTWARE_NAMES = re.compile(r"llvmpipe|softpipe|swrast|swiftshader", re.IGNORECASE)


@dataclass
class Card:
    kart: str | None  # the card's name; None: not known
    durum: str  # GOOD, WEAK, SOFTWARE or UNKNOWN
    neden: str  # Turkish, for the reader

    @property
    def warning(self) -> bool:
        return self.durum in (WEAK, SOFTWARE)


def short_name(renderer: str) -> str:
    """GL_RENDERER without the driver's details: "AMD Radeon RX 6600M (radeonsi, ...)" -> "AMD Radeon RX 6600M"."""
    name = renderer.split(" (")[0].split("/PCIe")[0]
    return name.removeprefix("Mesa ").replace("(R)", "").replace("(TM)", "").replace("(tm)", "").strip()


def inside_processor(renderer: str) -> bool:
    """The weak card inside the processor. AMD names those "... Graphics" with no RX / Pro model; every Intel is one
    except the Arc cards with a model number (A770, B580)."""
    name = short_name(renderer)
    if re.search(r"\bIntel\b", name):
        return not re.search(r"\bArc\b.*\b[AB]\d{3}", name)
    return bool(re.search(r"\b(AMD|ATI|Radeon)\b", name)) and name.endswith("Graphics")


def strong_asked(environment: dict[str, str]) -> str | None:
    """The setting of the Gazebo process that asks for the computer's other card, as "NAME=value"; None: none."""
    if environment.get("DRI_PRIME", "") not in ("", "0"):
        return f"DRI_PRIME={environment['DRI_PRIME']}"
    if environment.get("__NV_PRIME_RENDER_OFFLOAD", "") not in ("", "0"):
        return f"__NV_PRIME_RENDER_OFFLOAD={environment['__NV_PRIME_RENDER_OFFLOAD']}"
    return None


def judge(renderer: str | None, asked: str | None, cards: int) -> Card:
    """asked: strong_asked(); cards: how many graphics cards the computer sees."""
    if not renderer:
        return Card(None, UNKNOWN, "Gazebo hangi kartla çizdiğini henüz yazmadı")
    name = short_name(renderer)
    if SOFTWARE_NAMES.search(renderer):
        return Card(name, SOFTWARE, "ekran kartı kullanılmıyor, görüntüyü işlemci çiziyor: sim çok yavaş koşar")
    if not inside_processor(renderer):
        return Card(name, GOOD, "ayrı ekran kartı")
    if cards > 1:
        return Card(
            name, WEAK, "bilgisayarda başka bir ekran kartı var ama Gazebo zayıf olanla çiziyor: sim yavaş koşabilir"
        )
    if asked:
        return Card(name, WEAK, f"güçlü kart istendi ({asked}) ama bilgisayarda görünmüyor: sim yavaş koşabilir")
    return Card(name, GOOD, "işlemcinin içindeki kart; bilgisayarda başka kart yok")


def renderer_of(log: str) -> str | None:
    """The newest GL_RENDERER of an ogre2.log."""
    found = re.findall(r"GL_RENDERER = (.+)", log)
    return found[-1].strip() if found else None


def gazebo_of(partition: str | None, proc: Path) -> tuple[str | None, dict[str, str]]:
    """(GL_RENDERER, environment) of this partition's Gazebo; the server (it draws the camera) before the window."""
    window: tuple[str | None, dict[str, str]] = (None, {})
    for entry in sorted(proc.iterdir()):
        if not entry.name.isdigit():
            continue
        try:
            words = (entry / "cmdline").read_bytes().decode(errors="replace").replace("\0", " ").split()
            if "sim" not in words[:3] or not any(Path(w).name == "gz" for w in words[:2]):
                continue
            pairs = (entry / "environ").read_bytes().decode(errors="replace").split("\0")
            environment = dict(p.split("=", 1) for p in pairs if "=" in p)
            if (environment.get("GZ_PARTITION") or None) != (partition or None):
                continue
            for fd in (entry / "fd").iterdir():
                if not os.readlink(fd).endswith(LOG):
                    continue
                renderer = renderer_of(fd.read_text(errors="replace"))  # through the descriptor: this process's file
                if "-s" in words and renderer:
                    return renderer, environment
                window = (renderer or window[0], environment)
        except OSError:  # it ended meanwhile, or is another user's
            continue
    return window


def count_cards(pci: Path) -> int:
    """How many display controllers (PCI class 03) the computer sees, with or without a driver."""
    count = 0
    for entry in pci.glob("*/class"):
        try:
            count += entry.read_text().startswith("0x03")
        except OSError:
            continue
    return count


def look(partition: str | None, proc: Path = Path("/proc"), pci: Path = Path("/sys/bus/pci/devices")) -> Card:
    """The card the running Gazebo of this partition draws with."""
    renderer, environment = gazebo_of(partition, proc)
    return judge(renderer, strong_asked(environment), count_cards(pci))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Açık simin hangi ekran kartıyla çizildiğini söyler.")
    parser.add_argument("--json", action="store_true", help="arayüz için tek JSON nesnesi")
    arguments = parser.parse_args(argv)
    card = look(os.environ.get("GZ_PARTITION"))
    if arguments.json:
        print(json.dumps(asdict(card), ensure_ascii=False))
    else:
        print(f"{'UYARI: ' if card.warning else ''}Ekran kartı: {card.kart or 'bilinmiyor'} · {card.neden}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
