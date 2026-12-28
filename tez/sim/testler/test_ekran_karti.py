"""Which graphics card draws the sim (ekran_karti.py), from a made-up /proc and PCI bus."""

import json
import os

import pytest

import ekran_karti as ek

RX = "AMD Radeon RX 6600M (radeonsi, navi23, LLVM 20.1.2, DRM 3.64, 7.0.0-44-generic)"
INSIDE = "AMD Radeon Graphics (radeonsi, renoir, ACO, DRM 3.64, 7.0.0-44-generic)"


def gazebo(proc, pid, renderer, partition="k", words=("gz", "sim", "-r", "-s", "dunya.sdf"), **environment):
    entry = proc / str(pid)
    (entry / "fd").mkdir(parents=True)
    (entry / "cmdline").write_bytes("\0".join(words).encode() + b"\0")
    environment = {"HOME": "/x", **({"GZ_PARTITION": partition} if partition else {}), **environment}
    (entry / "environ").write_bytes("\0".join(f"{k}={v}" for k, v in environment.items()).encode())
    log = proc / f"{pid}.d" / "ogre2.log"
    log.parent.mkdir()
    log.write_text("21:06:42: GL_VENDOR = AMD\n" + (f"21:06:42: GL_RENDERER = {renderer}\n" if renderer else ""))
    os.symlink(log, entry / "fd" / "40")


def bus(folder, *classes):
    for i, c in enumerate(classes):
        (folder / f"0000:0{i}:00.0").mkdir(parents=True)
        (folder / f"0000:0{i}:00.0" / "class").write_text(c + "\n")
    return folder


@pytest.mark.parametrize(
    ("renderer", "name", "inside"),
    [
        (RX, "AMD Radeon RX 6600M", False),
        (INSIDE, "AMD Radeon Graphics", True),
        ("AMD Radeon Vega 8 Graphics (radeonsi, raven, LLVM 15.0.7)", "AMD Radeon Vega 8 Graphics", True),
        ("AMD Radeon 780M Graphics (radeonsi, phoenix)", "AMD Radeon 780M Graphics", True),
        ("NVIDIA GeForce RTX 3050 Laptop GPU/PCIe/SSE2", "NVIDIA GeForce RTX 3050 Laptop GPU", False),
        ("Mesa Intel(R) UHD Graphics 620 (KBL GT2)", "Intel UHD Graphics 620", True),
        ("Mesa Intel(R) Arc(tm) Graphics (MTL)", "Intel Arc Graphics", True),
        ("Mesa Intel(R) Arc(tm) A770 Graphics (DG2)", "Intel Arc A770 Graphics", False),
    ],
)
def test_the_name_and_whether_the_card_is_the_one_inside_the_processor(renderer, name, inside):
    assert ek.short_name(renderer) == name
    assert ek.inside_processor(renderer) is inside


@pytest.mark.parametrize(
    ("renderer", "asked", "cards", "state", "said"),
    [
        (RX, "DRI_PRIME=1", 2, ek.GOOD, "ayrı ekran kartı"),
        (INSIDE, "DRI_PRIME=1", 1, ek.WEAK, "DRI_PRIME=1"),  # 27.12.2026: the strong card was gone
        (INSIDE, None, 2, ek.WEAK, "başka bir ekran kartı var"),
        (INSIDE, None, 1, ek.GOOD, "başka kart yok"),  # a computer with this card only: no warning for ever
        ("llvmpipe (LLVM 20.1.2, 256 bits)", None, 1, ek.SOFTWARE, "işlemci çiziyor"),
        (None, "DRI_PRIME=1", 1, ek.UNKNOWN, "henüz yazmadı"),
    ],
)
def test_the_judgement(renderer, asked, cards, state, said):
    card = ek.judge(renderer, asked, cards)
    assert card.durum == state and said in card.neden
    assert card.warning is (state in (ek.WEAK, ek.SOFTWARE))


def test_the_card_is_the_one_of_the_gazebo_of_this_partition(tmp_path):
    proc, pci = tmp_path / "proc", bus(tmp_path / "pci", "0x030000", "0x060400", "0x020000")
    gazebo(proc, 10, RX, partition="another")
    gazebo(proc, 11, INSIDE, partition="k", DRI_PRIME="1")
    gazebo(proc, 12, RX, partition="k", words=("not-gz", "sim"))
    assert ek.look("k", proc, pci).durum == ek.WEAK
    assert ek.look("another", proc, pci).kart == "AMD Radeon RX 6600M"
    assert ek.look(None, proc, pci) == ek.Card(None, ek.UNKNOWN, "Gazebo hangi kartla çizdiğini henüz yazmadı")


def test_the_server_counts_before_the_window_and_a_renamed_gz_is_found(tmp_path):
    proc = tmp_path / "proc"
    gazebo(proc, 10, INSIDE, partition=None, words=("gz sim -g   ",))
    assert ek.gazebo_of(None, proc)[0] == INSIDE  # the window's, while the server has said nothing
    gazebo(proc, 11, RX, partition=None, words=("gz sim --verbose=1 -r -s dunya.sdf",))
    assert ek.gazebo_of(None, proc)[0] == RX


def test_a_log_without_the_line_yet_and_the_newest_of_two(tmp_path):
    proc = tmp_path / "proc"
    gazebo(proc, 10, None)
    assert ek.gazebo_of("k", proc)[0] is None
    assert ek.renderer_of(f"1: GL_RENDERER = {RX}\n2: GL_RENDERER = {INSIDE}\n") == INSIDE


def test_display_controllers_are_counted_with_or_without_a_driver(tmp_path):
    assert ek.count_cards(bus(tmp_path / "pci", "0x030000", "0x038000", "0x030200", "0x040300")) == 3


def test_the_json_the_interface_reads(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ek, "look", lambda partition: ek.judge(INSIDE, "DRI_PRIME=1", 1))
    assert ek.main(["--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "kart": "AMD Radeon Graphics",
        "durum": "zayif",
        "neden": "güçlü kart istendi (DRI_PRIME=1) ama bilgisayarda görünmüyor: sim yavaş koşabilir",
    }
    ek.main([])
    assert capsys.readouterr().out.startswith("UYARI: Ekran kartı: AMD Radeon Graphics · güçlü kart istendi")
