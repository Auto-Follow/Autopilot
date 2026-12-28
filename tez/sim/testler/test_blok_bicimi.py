"""What goes in and out of the blocks of the PX4 and sim side (the open blocks design).

They let a person see why the chain does not break when the code inside a block changes. The interface (m20) shows, on
every card, what goes in and what comes out: from which block, to which block, in what format (carrier, fields with
units, expected rate) and the live value, checked against that format. The format of an arrow is written once, on the
output of the block that makes it; an input names where it comes from (from). Where an output goes is not written: it is
found from the inputs.

These tests keep the cards from falling behind the code: every live path and every field of a card is in the message
the real script sends (the bridge from FakePx4's ULog stream, kutu_paylas and konum_paylas against sahte's Gazebo,
kayit's RecordState, the plugin's RotaDosyasi.hpp through its driver), and the value fits the format. The checker is
a copy of Vision's (vision/zincir/katalog.py, bicim_denetle): the repositories do not depend on each other (rule 7).
"""

import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml
from test_bloklar import FOLDER, SLOTS, CardError, cards, read_card
from test_kayit import arguments
from test_px4_kopru import FakePx4, flight
from test_rota_dosyasi import driver, status  # noqa: F401 (driver: the fixture, built once a module)

import kayit
import konum_paylas
import kutu_paylas
import sahte
import sim_ortak
from sahte import SahteSim

# the slots of Vision's catalogue (config/bloklar/ of Auto-Follow/Vision): an input here may come from one of them;
# their cards are not read (rule 7)
VISION_SLOTS = {"kare_kaynagi", "algilayici", "hedef_secici", "pikselden_yon", "bozucu", "gonderici"}
DIRECTION_TOLERANCE = 1e-3  # the chain's YON_TOLERANSI (and the follow mode's check of the norm)


def value_at(root: Any, path: str) -> tuple[bool, Any]:
    """(found, value) at a dotted path of a live message: a dict's key, a list's index."""
    value = root
    for part in path.split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and re.fullmatch(r"\d+", part) and int(part) < len(value):
            value = value[int(part)]
        else:
            return False, None
    return True, value


def is_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def misfit_list(name: str, value: Any, length: int | None, norm: float | None) -> str | None:
    if not isinstance(value, list):
        return f"{name} liste olmalı, gelen: {value!r}"
    if length is not None and len(value) != length:
        return f"{name} {length} değer olmalı, gelen {len(value)}"
    if norm is not None:
        if not all(is_number(x) and math.isfinite(x) for x in value):
            return f"{name} sonlu sayı olmalı, gelen: {value!r}"
        size = math.sqrt(sum(x * x for x in value))
        if abs(size - norm) >= DIRECTION_TOLERANCE:
            return f"{name} uzunluğu {norm:g} olmalı, gelen {size:.4f}"
    return None


def misfit(end: dict[str, Any], value: Any) -> str | None:
    """None when a live value fits an end's format, else what does not (Turkish). null fits (end's empty says it)."""
    if value is None:
        return None
    if "len" in end or "norm" in end:
        reason = misfit_list("değer", value, end.get("len"), end.get("norm"))
        if reason:
            return reason
    for field in end.get("fields", []):
        if "key" not in field:
            continue
        name = field["name"]
        found, x = value_at(value, str(field["key"]))
        if not found:
            return f"{name} yok"
        if x is None:
            continue
        if "len" in field or "norm" in field:
            reason = misfit_list(name, x, field.get("len"), field.get("norm"))
            if reason:
                return reason
        for y in x if isinstance(x, list) else [x]:
            if y is None or not ("min" in field or "max" in field):
                continue
            if not is_number(y) or not math.isfinite(y):
                return f"{name} sonlu sayı olmalı, gelen: {y!r}"
            if "min" in field and y < field["min"]:
                return f"{name} en az {field['min']:g} olmalı, gelen {y:g}"
            if "max" in field and y > field["max"]:
                return f"{name} en çok {field['max']:g} olmalı, gelen {y:g}"
    return None


def fits(slot: str, entry: dict[str, Any]) -> None:
    """Every live path of the slot's card is in the real message, has every keyed field, and fits the format."""
    card = cards()[slot]
    for side in ("input", "output"):
        end = card[side]
        if "live" not in end:
            continue
        found, value = value_at(entry, end["live"])
        assert found, (slot, side, end["live"], entry.get(side))
        assert value is not None, (slot, side, "the test must give a message with a value")
        for field in end.get("fields", []):
            if "key" in field:
                assert value_at(value, str(field["key"]))[0], (slot, side, field["name"], value)
        assert misfit(end, value) is None, (slot, side, misfit(end, value), value)


def source_slot(source: str | dict[str, str]) -> str:
    return source if isinstance(source, str) else source["slot"]


# --- the cards ----------------------------------------------------------------------------------------------------


def test_every_output_has_its_format_and_every_input_its_source() -> None:
    for slot, card in cards().items():
        output, input_ = card["output"], card["input"]
        for key in ("carrier", "fields"):
            assert key in output, (slot, "output", key)
        assert ("live" in output) != ("no_live" in output), slot  # live, or why not; never both
        assert "from" in input_ and "from" not in output, slot
        assert {source_slot(s) for s in input_["from"]} <= set(SLOTS) | VISION_SLOTS, slot
        first = input_["from"][0] if input_["from"] else None
        if first is None or (isinstance(first, dict) and "via" in first):  # changed on the way, or made by no block
            for key in ("carrier", "fields"):
                assert key in input_, (slot, "input", key)
            assert ("live" in input_) != ("no_live" in input_), slot
        for end in (input_, output):
            for field in end.get("fields", []):
                assert field["unit"], (slot, field["name"])


def test_the_arrows_of_this_side_have_the_same_kind_or_say_how_it_changes() -> None:
    found = cards()
    for slot, card in found.items():
        for source in card["input"]["from"]:
            name = source_slot(source)
            if name not in found:
                continue  # a Vision block: the interface checks it with both catalogues
            same = found[name]["output"]["kind"] == card["input"]["kind"]
            assert same or (isinstance(source, dict) and "via" in source), (name, "→", slot)


def test_the_loop_closes_in_the_world() -> None:
    """Where an output goes is found from the inputs: the drone and the route go into the world, the world into the
    ground truth, the record and the position."""
    found = cards()
    to = {slot: [s for s, c in found.items() if slot in map(source_slot, c["input"]["from"])] for slot in found}
    assert to["dron"] == ["dunya_insan", "kayit"]
    assert to["rota"] == ["dunya_insan"]
    assert to["dunya_insan"] == ["ground_truth", "kayit", "konum_kaynagi"]
    assert to["konum_kaynagi"] == ["takip_modu"]
    assert to["takip_modu"] == ["dron"]


@pytest.mark.parametrize(
    ("change", "error"),
    [
        (lambda c: c["output"].update(renk="mavi"), "output.renk bilinmeyen anahtar"),
        (lambda c: c["output"].update({"from": ["dron"]}), "output.from olmaz"),
        (lambda c: c["input"]["from"].append({"when": "x"}), "input.from[2].slot eksik"),  # after dron and rota
        (lambda c: c["output"]["fields"][0].pop("unit"), "output.fields[0].unit eksik"),
        (lambda c: c["output"]["fields"][0].update(renk=1), "output.fields[0].renk bilinmeyen anahtar"),
        (lambda c: c["output"].update(live="output"), "live ile no_live birlikte olmaz"),
        (lambda c: c["output"].update(hz=0), "hz 0'dan büyük"),
        (lambda c: c["input"].update(live="a.*.b"), "* yalnız sonda"),
        (lambda c: c["output"]["fields"].append(dict(c["output"]["fields"][0])), "'image' iki kez"),
        (lambda c: c["output"].update(signal="x" * 41), "output.signal en çok 40 karakter"),
        (lambda c: c["output"].update(link=3), "output.link türü yanlış"),
        (lambda c: c["output"].update(lamp_note=3), "output.lamp_note türü yanlış"),
        (lambda c: c["output"].update(empty="x", lamp_empty="x" * 13), "output.lamp_empty en çok 12 karakter"),
        (lambda c: c["output"].update(lamp_empty="yok"), "lamp_empty yalnız empty ile"),
        (lambda c: c["options"][0].update(input={"signal": "x"}), "options[0].input.link eksik"),
        (
            lambda c: c["options"][0].update(input={"signal": "x" * 41, "link": "y"}),
            "options[0].input.signal en çok 40",
        ),
    ],
)
def test_a_wrong_end_is_refused_in_turkish(tmp_path: Path, change: Any, error: str) -> None:
    card = yaml.safe_load((FOLDER / "dunya_insan.yaml").read_text(encoding="utf-8"))
    change(card)
    path = tmp_path / "dunya_insan.yaml"
    path.write_text(yaml.safe_dump(card, allow_unicode=True), encoding="utf-8")
    with pytest.raises(CardError, match=re.escape(error)):
        read_card(path)


def test_a_short_end_of_before_is_still_read(tmp_path: Path) -> None:
    card = yaml.safe_load((FOLDER / "dunya_insan.yaml").read_text(encoding="utf-8"))
    card["input"], card["output"] = {"kind": "none", "text": "—"}, {"kind": "scene", "text": "sahne"}
    path = tmp_path / "dunya_insan.yaml"
    path.write_text(yaml.safe_dump(card, allow_unicode=True), encoding="utf-8")
    assert read_card(path)["output"] == {"kind": "scene", "text": "sahne"}


# --- the cards against the real messages ----------------------------------------------------------------------------


def test_the_follow_mode_and_the_drone_fit_the_bridges_real_messages() -> None:
    px4 = FakePx4()
    px4.start_stream(flight(yaw_cmd=0.5, alt_hold_z=-5.0))
    px4.clock.now += 0.2
    px4.bridge.tick()
    follow, drone = px4.last("takip_modu"), px4.last("dron")
    assert follow["status"] == "running" and drone["status"] == "running"
    fits("takip_modu", follow)
    fits("dron", drone)
    # the AF_LOS the mode reports is the one Vision's sender makes: the names of the card are the follow mode's fields
    assert [f["name"] for f in cards()["takip_modu"]["input"]["fields"]] == list(follow["input"])
    assert follow["output"]["auto_follow"]["guidance"]["vel_cmd"] == [1.5, 0.0]
    assert drone["input"]["vel_sp"][2] is None  # an axis without a request: null, which the format allows


def test_without_the_follow_mode_the_follow_card_says_empty() -> None:
    px4 = FakePx4()
    px4.wait(0.2)
    follow = px4.last("takip_modu")
    card = cards()["takip_modu"]
    for side in ("input", "output"):
        found, value = value_at(follow, card[side]["live"])
        assert value is None and card[side]["empty"], side  # null (or nothing yet): the card tells what it means


def hip(t: float) -> tuple[float, float, float]:
    """In front of the camera, walking to the left (the ground truth sees it)."""
    return (13.0 + 1.5 * t, 4.0, sim_ortak.HIP_HEIGHT)


def published_status(sim: SahteSim) -> list[dict[str, Any]]:
    return [json.loads(message.data) for message in sim.node.publishers[sim_ortak.STATUS_TOPIC].messages]


def test_the_ground_truth_fits_kutu_paylas_real_status(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = SahteSim(monkeypatch, kutu_paylas, sahte.scenario(3.0, lambda t: (13.0, 0.5 * t, 1.0)))  # in the picture
    monkeypatch.setattr(sys, "argv", ["kutu_paylas.py"])
    kutu_paylas.main()
    running = [s for s in published_status(sim) if s["status"] == "running" and s["output"]["box"] is not None]
    assert running
    for entry in running:
        fits("ground_truth", entry)


def test_the_position_fits_konum_paylas_real_status(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = SahteSim(monkeypatch, konum_paylas, sahte.scenario(4.0, hip))
    monkeypatch.setattr(sys, "argv", ["konum_paylas.py"])
    konum_paylas.main()
    running = [s for s in published_status(sim) if s["status"] == "running"]
    assert running
    for entry in running:
        fits("konum_kaynagi", entry)


def test_the_record_fits_its_real_status(tmp_path: Path) -> None:
    px4 = kayit.Px4(1, 0, tmp_path, tmp_path)
    recording = kayit.Recording(tmp_path, arguments(), px4, print)
    recording.on_clock(sahte.clock(10.0))
    recording.on_clock(sahte.clock(16.0))
    entry = kayit.RecordState(recording, started=100.0, t_start=10.0).entry(101.0)
    fits("kayit", entry)


def test_the_route_fits_the_plugins_real_status(driver: Path) -> None:  # noqa: F811 (the fixture)
    message = json.loads(
        status(driver, status="running", command="rota", route="takip_testi", section="donus", percent=41, line=57,
               text="git 44 30 1.6", job="git")
    )  # fmt: skip
    fits("rota", message)


# --- the data's name and its carrier on every end (20.12) -------------------------------------------------------------
# The neighbouring blocks are already on the screen; an end names the data instead (signal: a MAVLink message, a uORB or
# gz topic, a value) and how it travels (link; link_real when the real flight differs), as PX4's architecture diagram
# labels its arrows. Every name is looked for in the code that makes it.

PX4 = Path(__file__).resolve().parents[3]  # the PX4 tree of this repository
SIM = Path(__file__).resolve().parents[1]


def gz_topics(link: str) -> list[str]:
    """The gz topics a carrier names: "gz topic /a/b, …/c" -> ["/a/b", "…/c"]."""
    if "gz topic " not in link:
        return []
    return [t.strip() for t in link.split("gz topic ", 1)[1].split(",") if t.strip().startswith(("/", "…/"))]


def test_every_end_names_its_data_and_its_carrier() -> None:
    found = cards()
    blocks = {c["name"].casefold() for c in found.values()} | set(found) | VISION_SLOTS
    for slot, card in found.items():
        for side in ("input", "output"):
            end = card[side]
            assert isinstance(end.get("signal"), str) and end["signal"].strip(), (slot, side)
            assert len(end["signal"]) <= 40, (slot, side, end["signal"])
            assert isinstance(end.get("link"), str) and end["link"].strip(), (slot, side)
            assert end.get("link_real", "x").strip(), (slot, side)
            assert end["signal"].casefold() not in blocks, (slot, side)  # the data, not a block


def test_the_same_data_has_one_name_at_both_ends() -> None:
    """An arrow nothing changes on the way has one name at both ends (the input may say more of how it travels)."""
    found = cards()
    for slot, card in found.items():
        first = card["input"]["from"][0] if card["input"]["from"] else None
        if first is None or isinstance(first, dict) and "via" in first or source_slot(first) not in found:
            continue
        made, taken = found[source_slot(first)]["output"], card["input"]
        assert taken["signal"] == made["signal"], (source_slot(first), "→", slot)
        assert taken["link"].startswith(made["link"]), (source_slot(first), "→", slot)
        assert taken.get("link_real") == made.get("link_real"), (source_slot(first), "→", slot)


def test_follow_target_writes_its_own_input() -> None:
    """While PX4's own mode flies, Takip modu takes the shared position, not AF_LOS: the option says so
    (options[].input), with the name and the carrier of what Konum kaynağı sends (review of 21.12)."""
    found = cards()
    options = {o["option"]: o for o in found["takip_modu"]["options"]}
    taken, made = options["follow_target"]["input"], found["konum_kaynagi"]["output"]
    assert taken["from"] == ["konum_kaynagi"]
    for key in ("signal", "link", "link_real"):
        assert taken.get(key) == made.get(key), key
    assert taken["signal"] != found["takip_modu"]["input"]["signal"]
    assert "input" not in options["auto_follow"]  # the card's own input is this option's


def test_uorb_topics_are_px4_messages() -> None:
    """An end that travels on uORB names its topic first; the topic is a message of PX4's msg/."""
    found, named = cards(), 0
    for slot, card in found.items():
        for side in ("input", "output"):
            end = card[side]
            if end["link"] != "uORB":
                continue
            topic = end["signal"].split()[0]
            message = "".join(part.capitalize() for part in topic.split("_")) + ".msg"
            assert list(PX4.glob(f"msg/**/{message}")), (slot, side, topic)
            named += 1
    assert named >= 2  # Takip modu's output and Dron's input


def test_mavlink_messages_and_ports_are_the_scripts() -> None:
    found = cards()
    sender = (SIM / "yon_paylas.py").read_text(encoding="utf-8")
    los = found["takip_modu"]["input"]
    assert "AF_LOS" in los["signal"] and 'NAME = b"AF_LOS"' in sender
    assert "DEBUG_FLOAT_ARRAY" in los["link"] and "debug_float_array_send" in sender
    assert "MAVLink 2" in los["link"] and 'os.environ["MAVLINK20"] = "1"' in sender
    assert "UDP 14540" in los["link"] and 'default="udpin:127.0.0.1:14540"' in sender
    assert "TELEM2" in los["link_real"] and "UART" in los["link_real"]
    position = found["konum_kaynagi"]["output"]
    script = (SIM / "konum_paylas.py").read_text(encoding="utf-8")
    assert "FOLLOW_TARGET" in position["signal"] and "follow_target_send" in script
    assert "UDP 14030" in position["link"] and 'default="udpin:127.0.0.1:14030"' in script
    assert "MAVLink 2" in position["link"]  # test_the_position_goes_out_as_mavlink_2
    assert "UDP 5600" in found["kayit"]["input"]["link"] and "default=5600" in (SIM / "kayit.py").read_text("utf-8")


POSITION_LINK = """
import socket, sys, time
from pymavlink import mavutil
import pymavlink.dialects.v20.common as v20
px4 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
px4.bind(("127.0.0.1", 0))
px4.settimeout(5)
link = mavutil.mavlink_connection("udpin:127.0.0.1:0")
mavlink = v20.MAVLink(None, 1, 1)
px4.sendto(mavlink.heartbeat_encode(2, 12, 0, 0, 3).pack(mavlink), link.port.getsockname())
assert link.wait_heartbeat(timeout=5) is not None
link.mav.follow_target_send(1, 1, 0, 0, 0.0, [0.0] * 3, [0.0] * 3, [0.0] * 4, [0.0] * 3, [0.0] * 3, 0)
print(px4.recv(300)[0])
"""


def test_the_position_goes_out_as_mavlink_2() -> None:
    """konum_paylas.py asks for no version: pymavlink answers PX4's MAVLink 2 with MAVLink 2 (its first byte 0xfd).

    In a process of its own: yon_paylas, which other tests import, asks for MAVLink 2 for the whole process.
    """
    assert "MAVLINK20" not in (SIM / "konum_paylas.py").read_text(encoding="utf-8")
    environment = {k: v for k, v in os.environ.items() if k != "MAVLINK20"}
    run = subprocess.run(
        [sys.executable, "-c", POSITION_LINK], env=environment, capture_output=True, text=True, timeout=30
    )
    assert run.stdout.strip() == str(0xFD), run.stderr


def test_gz_topics_are_the_ones_the_sim_publishes() -> None:
    world, drone = sim_ortak.WORLD, sim_ortak.DRONE
    esc = (PX4 / "src/modules/simulation/gz_bridge/GZMixingInterfaceESC.cpp").read_text(encoding="utf-8")
    assert '"/" + model_name + "/command/motor_speed"' in esc and "Advertise<gz::msgs::Actuators>" in esc
    known = {
        sim_ortak.pose_topic(world), sim_ortak.camera_topic(world, drone, "image"),
        sim_ortak.camera_topic(world, drone, "camera_info"), f"/{drone}/command/motor_speed",
        *(sim_ortak.person_topic(what) for what in ("rota", "hiz", "cmd_vel", "kutu")),
    }  # fmt: skip
    assert kutu_paylas.BOX_TOPIC == sim_ortak.person_topic("kutu")
    named = 0
    for slot, card in cards().items():
        for side in ("input", "output"):
            for topic in gz_topics(card[side]["link"]):
                tail = topic.removeprefix("…")
                assert any(k == topic or topic.startswith("…") and k.endswith(tail) for k in known), (slot, side, topic)
                named += 1
    assert named >= 8
    assert gz_topics(cards()["dron"]["output"]["link"]), "Dron's output: the motor commands' gz topic"
    assert "PWM" in cards()["dron"]["output"]["link_real"] and "DShot" in cards()["dron"]["output"]["link_real"]


def test_the_drone_card_says_its_live_values_are_measured() -> None:
    """The arrow carries the motor commands; the card's live line is what PX4 measures: the card says so."""
    out = cards()["dron"]["output"]
    assert out["signal"].startswith("motor komutları")
    assert all(f["what"].startswith("ölçülen") for f in out["fields"]), out["fields"]
    assert "ölçülen" in out["text"]
    assert "motor komutuna değil" in out["lamp_note"] and "ölçülen" in out["lamp_note"]  # the lamp's tip


# --- the checker itself ---------------------------------------------------------------------------------------------


def test_the_checker_says_what_does_not_fit() -> None:
    truth = cards()["ground_truth"]["output"]
    good = {"t": 1.0, "box": [1.0, 2.0, 3.0, 4.0], "visible": 1.0, "direction": [1.0, 0.0, 0.0], "range_m": 5.0,
            "target": True}  # fmt: skip
    assert misfit(truth, good) is None
    assert misfit(truth, {**good, "box": None, "direction": None}) is None  # behind the camera: empty
    assert misfit(truth, {**good, "direction": [1.0, 1.0, 0.0]}) == "direction uzunluğu 1 olmalı, gelen 1.4142"
    assert misfit(truth, {**good, "box": [1.0, 2.0]}) == "box 4 değer olmalı, gelen 2"
    assert misfit(truth, {**good, "visible": 1.5}) == "visible en çok 1 olmalı, gelen 1.5"
    assert misfit(truth, {k: v for k, v in good.items() if k != "range_m"}) == "range_m yok"
    assert value_at({"a": [{"b": 2}]}, "a.0.b") == (True, 2)
    assert value_at({"a": [1]}, "a.3") == (False, None)
