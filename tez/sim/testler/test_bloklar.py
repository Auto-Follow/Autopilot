"""The block catalogue of the PX4 and sim side, tez/sim/bloklar/<slot>.yaml (the open blocks design; m06 spec
requirement 12): every file fits the schema, and what a card names is really there: the paths of the code, the short
commands, the PX4 parameters (the follow mode's AF_* from its module.yaml), the limits of the settings, the routes and
the video choices of the record. The card must not fall behind the code.

The schema is the one of the m12 spec ("Varsayımlar", "Blok kataloğu") with four additions of m06 (row, params,
param_prefix, the swap values). Three of its keys are Turkish (the fourth, yuvalar, is one of
the status message of the chain): ayarlar (settings, of a card and of an option), metrikler (metrics) and gercek
(ground truth, of a metric); the others are English. Vision's own reader (vision/zincir/katalog.py) is not imported: the
repositories do not depend on each other (rule 7); the small checker below holds the same rules.

The follow module is not on the m06 branch: its parameters are read from src/modules/auto_follow/module.yaml when it is
in this tree, else from the file AUTO_FOLLOW_MODULE_YAML names (e.g. a merged trial tree); without either the test is
skipped and says why.
"""

import argparse
import functools
import json
import os
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

import kamera_kaydi
import konum_paylas
import kutu_paylas
import sim_ortak

SIM = Path(__file__).resolve().parent.parent
REPO = SIM.parent.parent
FOLDER = SIM / "bloklar"
FOLLOW_MODULE = Path("src/modules/auto_follow")
FOLLOW_MODULE_ENV = "AUTO_FOLLOW_MODULE_YAML"

SLOTS = {  # slot: (order, row)
    "takip_modu": (7, "pipeline"),
    "dron": (8, "pipeline"),
    "dunya_insan": (9, "sim"),
    "rota": (10, "sim"),
    "ground_truth": (11, "sim"),
    "kayit": (12, "sim"),
    "konum_kaynagi": (13, "konum"),
}
ROWS = ("pipeline", "sim", "konum")
SWAPS = ("live", "restart", "build", "sim_restart")  # a card: how a change of option takes effect
SETTING_SWAPS = ("live", "recipe", "restart", "sim_restart")
ONLY = ("sim", "pi")

# key -> (types, required): the m12 schema, and row
CARD = {
    "slot": ((str,), True),
    "order": ((int,), True),
    "row": ((str,), True),
    "name": ((str,), True),
    "code_name": ((str,), True),
    "what": ((str,), True),
    "input": ((dict,), True),
    "output": ((dict,), True),
    "swap": ((str,), True),
    "options": ((list,), True),
    "ayarlar": ((dict,), True),
    "metrikler": ((dict,), True),
}
# an input or output; every key but kind and text is optional for the reader (blok_io, 12.12: what goes in and out,
# checked against the real messages in test_blok_bicimi.py; the same keys as Vision's reader)
END = {
    "kind": ((str,), True),
    "text": ((str,), True),
    "from": ((list,), False),  # input only: the blocks it comes from (a slot, or {slot, when, via})
    "carrier": ((str,), False),  # how the value travels
    "hz": ((int, float), False),  # [1/s] how often it is expected
    "rule": ((str,), False),  # what the code checks
    "live": ((str,), False),  # the path of the live value in the message the interface gets
    "no_live": ((str,), False),  # why it cannot be seen live
    "empty": ((str,), False),  # what an empty (null) live value means
    "lamp_empty": ((str,), False),  # the lamp's word for it ("hedef yok"); "yok": no message comes
    "lamp_note": ((str,), False),  # what the lamp follows, when that is not the named data
    "len": ((int,), False),  # the live value is a list of this many
    "norm": ((int, float), False),  # ... of this length (a direction: 1)
    "fields": ((list,), False),
    "signal": ((str,), False),  # the data's name: a MAVLink message, a uORB or gz topic, a value (20.12)
    "link": ((str,), False),  # how it travels in the sim: "uORB", "gz topic ...", "MAVLink 2 ..., UDP 14540"
    "link_real": ((str,), False),  # how it travels in the real flight, when that differs
}
SIGNAL_MAX = 40  # [characters] the data's name is the first words of the card's end line
LAMP_MAX = 12  # [characters] the lamp's word stands in the place of "geliyor" and "gecikiyor"
SOURCE = {"slot": ((str,), True), "when": ((str,), False), "via": ((str,), False)}
FIELD = {
    "name": ((str,), True),
    "unit": ((str,), True),
    "what": ((str,), False),
    "key": ((str, int), False),  # where it is in the live value (a dict's key path, a list's index)
    "len": ((int,), False),
    "norm": ((int, float), False),
    "min": ((int, float), False),
    "max": ((int, float), False),
}
# options[].input: what this option takes when it is not the card's input (Follow Target: the shared position); the same
# keys as Vision's reader
OPTION_INPUT = {
    "signal": ((str,), True),
    "link": ((str,), True),
    "link_real": ((str,), False),
    "link_replay": ((str,), False),  # where a playback reads it from
    "text": ((str,), False),
    "from": ((list,), False),
}
OPTION = {
    "option": ((str,), True),
    "name": ((str,), True),
    "owner": ((str,), True),
    "item": ((str,), True),
    "code": ((str,), True),
    "only": ((str,), False),
    "ayarlar": ((list,), False),
    "function": ((str,), False),
    "params": ((dict,), False),
    "param_prefix": ((str,), False),
    "input": ((dict,), False),
}
SETTING = {
    "name": ((str,), True),
    "default": ((int, float), True),
    "min": ((int, float), True),
    "max": ((int, float), True),
    "step": ((int, float), True),
    "unit": ((str,), True),
    "swap": ((str,), True),
    "what": ((str,), True),
}
METRIC = {
    "name": ((str,), True),
    "how": ((str,), True),
    "unit": ((str,), True),
    "gercek": ((bool,), True),
}


class CardError(ValueError):
    """A card that does not fit the schema: the file and the field."""


def check(file: str, where: str, data: Any, fields: dict[str, tuple]) -> None:
    if not isinstance(data, dict):
        raise CardError(f"{file}: {where or 'dosya'} 'anahtar: değer' bölümü olmalı")
    for key in data:
        if key not in fields:
            raise CardError(f"{file}: {where}{key} bilinmeyen anahtar")
    for key, (types, required) in fields.items():
        if key not in data:
            if required:
                raise CardError(f"{file}: {where}{key} eksik")
            continue
        value = data[key]
        if not isinstance(value, types) or (isinstance(value, bool) and bool not in types):
            raise CardError(f"{file}: {where}{key} türü yanlış: {value!r}")


def check_sources(file: str, end: str, sources: list[Any]) -> None:
    for i, source in enumerate(sources):
        if not isinstance(source, str):
            check(file, f"{end}.from[{i}].", source, SOURCE)


def check_signal(file: str, end: str, data: dict[str, Any]) -> None:
    if len(data.get("signal", "")) > SIGNAL_MAX:
        raise CardError(f"{file}: {end}.signal en çok {SIGNAL_MAX} karakter: {data['signal']!r}")


def check_option_input(file: str, end: str, data: Any) -> None:
    """The input of an option that takes other data than its card's input (options[].input)."""
    check(file, f"{end}.", data, OPTION_INPUT)
    check_sources(file, end, data.get("from", []))
    check_signal(file, end, data)


def check_end(file: str, end: str, data: Any) -> None:
    """An input or output of a card (blok_io): its keys, its sources, its fields."""
    check(file, f"{end}.", data, END)
    if "from" in data:
        if end != "input":
            raise CardError(f"{file}: output.from olmaz: nereye gittiği girdilerin from'undan çıkar")
        check_sources(file, end, data["from"])
    if "live" in data and "no_live" in data:
        raise CardError(f"{file}: {end}: live ile no_live birlikte olmaz")
    if "live" in data and "*" in data["live"].split(".")[:-1]:
        raise CardError(f"{file}: {end}.live: * yalnız sonda olur (kayıt listesi)")
    if "lamp_empty" in data and "empty" not in data:
        raise CardError(f"{file}: {end}: lamp_empty yalnız empty ile birlikte olur")
    if len(data.get("lamp_empty", "")) > LAMP_MAX:
        raise CardError(f"{file}: {end}.lamp_empty en çok {LAMP_MAX} karakter")
    check_signal(file, end, data)
    if "hz" in data and not data["hz"] > 0:
        raise CardError(f"{file}: {end}.hz 0'dan büyük olmalı [1/sn]")
    names: set[str] = set()
    for i, field in enumerate(data.get("fields", [])):
        check(file, f"{end}.fields[{i}].", field, FIELD)
        if field["name"] in names:
            raise CardError(f"{file}: {end}.fields: '{field['name']}' iki kez")
        names.add(field["name"])


def read_card(path: Path) -> dict[str, Any]:
    """One card, checked against the schema. Raises CardError."""
    file = path.name
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    check(file, "", data, CARD)
    for end in ("input", "output"):
        check_end(file, end, data[end])
    if data["row"] not in ROWS:
        raise CardError(f"{file}: row şunlardan biri olmalı: {', '.join(ROWS)}")
    if data["swap"] not in SWAPS:
        raise CardError(f"{file}: swap şunlardan biri olmalı: {', '.join(SWAPS)}")
    for i, option in enumerate(data["options"]):
        check(file, f"options[{i}].", option, OPTION)
        if option.get("only", "sim") not in ONLY:
            raise CardError(f"{file}: options[{i}].only şunlardan biri olmalı: {', '.join(ONLY)}")
        if "input" in option:
            check_option_input(file, f"options[{i}].input", option["input"])
        for name in option.get("ayarlar", []):
            if name not in data["ayarlar"]:
                raise CardError(f"{file}: options[{i}].ayarlar: '{name}' ayarlar'da yok")
        for name, text in option.get("params", {}).items():
            if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,15}", name) or not isinstance(text, str) or not text:
                raise CardError(f"{file}: options[{i}].params: '{name}' bir PX4 parametresi ve açıklaması olmalı")
        if "param_prefix" in option and not re.fullmatch(r"[A-Z][A-Z0-9]*_", option["param_prefix"]):
            raise CardError(f"{file}: options[{i}].param_prefix bir PX4 parametre adının başı olmalı (ör. AF_)")
    for name, setting in data["ayarlar"].items():
        check(file, f"ayarlar.{name}.", setting, SETTING)
        if setting["swap"] not in SETTING_SWAPS:
            raise CardError(f"{file}: ayarlar.{name}.swap şunlardan biri olmalı: {', '.join(SETTING_SWAPS)}")
        if not setting["min"] <= setting["default"] <= setting["max"]:
            raise CardError(f"{file}: ayarlar.{name}.default min ile max arasında olmalı")
    for name, metric in data["metrikler"].items():
        check(file, f"metrikler.{name}.", metric, METRIC)
    if data["slot"] != path.stem:
        raise CardError(f"{file}: slot '{data['slot']}' dosyanın adıyla aynı olmalı")
    return data


def cards() -> dict[str, dict[str, Any]]:
    return {path.stem: read_card(path) for path in sorted(FOLDER.glob("*.yaml"))}


def options(slot: str | None = None) -> list[dict[str, Any]]:
    return [option for name, card in cards().items() if slot in (None, name) for option in card["options"]]


def follow_module() -> Path:
    """The follow module.yaml: in this tree, or the one AUTO_FOLLOW_MODULE_YAML names; else the test is skipped."""
    here = REPO / FOLLOW_MODULE / "module.yaml"
    if here.is_file():
        return here
    named = os.environ.get(FOLLOW_MODULE_ENV)
    if named and Path(named).is_file():
        return Path(named)
    pytest.skip(
        f"Takip modülü ({FOLLOW_MODULE}) bu dalda yok (m15 ayrı dalda) ve {FOLLOW_MODULE_ENV} bir dosya göstermiyor: "
        f"AF_* adları denetlenemedi. Birleşik bir ağacın module.yaml'ı ile: {FOLLOW_MODULE_ENV}=<yol> sim_test"
    )


def follow_params() -> dict[str, dict[str, Any]]:
    data = yaml.safe_load(follow_module().read_text(encoding="utf-8"))
    return {name: p for group in data["parameters"] for name, p in group["definitions"].items()}


@functools.cache
def px4_parameters() -> frozenset[str]:
    """The parameters defined in PX4's modules: PARAM_DEFINE_* in the .c files, the keys under definitions in the
    module.yaml files (read once)."""
    names: set[str] = set()
    for path in (REPO / "src" / "modules").rglob("*"):
        if path.suffix == ".c":
            names |= set(re.findall(r"PARAM_DEFINE_\w+\((\w+),", path.read_text(errors="replace")))
        elif path.name == "module.yaml":
            names |= set(re.findall(r"^\s+([A-Z][A-Z0-9_]+):", path.read_text(errors="replace"), re.MULTILINE))
    return frozenset(names)


def test_every_file_fits_the_schema() -> None:
    found = cards()
    assert set(found) == set(SLOTS)  # one card for every block of the PX4 side, the sim row and the position line
    for slot, card in found.items():
        assert (card["order"], card["row"]) == SLOTS[slot], slot
        assert card["options"], slot
        assert len({option["option"] for option in card["options"]}) == len(card["options"]), slot
        for metric in card["metrikler"].values():
            assert metric["how"].strip(), slot


@pytest.mark.parametrize(
    ("change", "error"),
    [
        (lambda c: c.update(rengi="mavi"), "rengi bilinmeyen anahtar"),
        (lambda c: c.pop("what"), "what eksik"),
        (lambda c: c.update(row="yan"), "row şunlardan biri"),
        (lambda c: c.update(swap="hemen"), "swap şunlardan biri"),
        (lambda c: c.update(order="7"), "order türü yanlış"),
        (lambda c: c["options"][0].update(only="laptop"), "only şunlardan biri"),
        (lambda c: c["options"][0].update(params={"af_vel_max": "küçük harf"}), "bir PX4 parametresi"),
        (lambda c: c["options"][0].update(param_prefix="af_"), "param_prefix bir PX4 parametre adının başı"),
        (lambda c: c["options"][0].update(param_prefix="AF"), "param_prefix bir PX4 parametre adının başı"),
        (lambda c: c["options"][0].update(ayarlar=["yok_boyle"]), "'yok_boyle' ayarlar'da yok"),
        (lambda c: c["ayarlar"]["insan_boyu"].update(default=2.5), "default min ile max arasında"),
        (lambda c: c["ayarlar"]["insan_boyu"].update(swap="hemen"), "insan_boyu.swap şunlardan biri"),
        (lambda c: c["metrikler"].update(x={"name": "x", "how": "y", "unit": "", "gercek": "evet"}), "türü yanlış"),
        (lambda c: c.update(settings=c.pop("ayarlar")), "settings bilinmeyen anahtar"),  # the English names of 49c
        (lambda c: c.update(slot="dunya"), "dosyanın adıyla aynı"),
    ],
)
def test_a_wrong_card_is_refused(tmp_path: Path, change: Any, error: str) -> None:
    card = yaml.safe_load((FOLDER / "dunya_insan.yaml").read_text(encoding="utf-8"))
    change(card)
    path = tmp_path / "dunya_insan.yaml"
    path.write_text(yaml.safe_dump(card, allow_unicode=True), encoding="utf-8")
    with pytest.raises(CardError, match=re.escape(error)):
        read_card(path)


def test_the_paths_of_the_code_are_there() -> None:
    """Every path a card names (tez/..., src/...) is in this repository; the follow mode's folder only where its module
    is."""
    checked = 0
    for option in options():
        for path in re.findall(r"(?<![\w/])((?:tez|src)/[\w./-]+)", option["code"]):
            path = path.rstrip(".")
            if Path(path).is_relative_to(FOLLOW_MODULE) and not (REPO / FOLLOW_MODULE).is_dir():
                continue  # m15's own branch (test_every_parameter_of_the_follow_module_is_on_the_card)
            assert (REPO / path).exists(), f"{option['option']}: {path}"
            checked += 1
    assert checked >= 20


def test_the_short_commands_are_there() -> None:
    """Every short command a card names (sim_...) is one of tez/sim/komutlar/."""
    commands = {path.name for path in (SIM / "komutlar").iterdir()}
    texts = [option["code"] for option in options()]
    texts += [setting["what"] for card in cards().values() for setting in card["ayarlar"].values()]
    named = set()
    for text in texts:
        named |= set(re.findall(r"(?<![\w/.])(sim_[a-z0-9_]+|ozet|karsilastir)(?![\w.])", text))
    assert named >= {"sim_kutu_paylas", "sim_konum_paylas", "sim_kayit", "sim_rota"}
    assert named <= commands - {"ozet", "karsilastir"}, named - commands  # the old names


def test_the_px4_parameters_are_there() -> None:
    """The parameters of Follow Target and of the flight control are defined in PX4's source, and in the build's
    parameters.json when there is a build (the descriptions and limits the interface reads)."""
    names = {name for option in options() for name in option.get("params", {}) if not name.startswith("AF_")}
    assert {"FLW_TGT_DST", "MPC_XY_VEL_MAX"} <= names
    assert names <= px4_parameters(), names - px4_parameters()
    built = REPO / "build" / "px4_sitl_default" / "parameters.json"
    if built.is_file():
        known = {p["name"] for p in json.loads(built.read_text())["parameters"]}
        assert names <= known, names - known


def test_the_files_of_the_follow_mode_are_its_authors() -> None:
    """His folder holds the files the card names."""
    folder = follow_module().parent
    (auto_follow,) = [option for option in options("takip_modu") if option["option"] == "auto_follow"]
    for file in re.findall(r"\b(\w+\.(?:cpp|hpp))\b", auto_follow["code"]):
        assert (folder / file).is_file(), file


def test_every_parameter_of_the_follow_module_is_on_the_card() -> None:
    """Every AF_* of the follow module.yaml is on the card without a line for it (AF_ENABLE, and one added tomorrow):
    the card names a prefix; the names it gives a Turkish line are his (none left behind by a rename)."""
    (auto_follow,) = [option for option in options("takip_modu") if option["option"] == "auto_follow"]
    his = set(follow_params())
    prefix = auto_follow.get("param_prefix", "")
    assert prefix and all(name.startswith(prefix) for name in his)
    assert set(auto_follow.get("params", {})) <= his, set(auto_follow.get("params", {})) - his


def test_the_settings_are_those_of_the_code() -> None:
    """The settings of the cards and their limits are the code's: a new setting needs a check here."""
    settings = {name: s for card in cards().values() for name, s in card["ayarlar"].items()}
    assert set(settings) == {"insan_boyu", "hata", "dolasma", "guncelleme", "hiz_gurultusu", "gorunen_esigi"}

    height = settings["insan_boyu"]
    header = (SIM / "plugins" / "insan_hareket" / "InsanBoyu.hpp").read_text()

    def constant(name: str) -> float:
        return float(re.search(rf"^constexpr double {name} = (\S+);", header, re.MULTILINE).group(1))

    assert (height["min"], height["max"]) == (constant("kMinHeight"), constant("kMaxHeight"))
    assert height["default"] == sim_ortak.PERSON_HEIGHT == constant("kDefaultHeight")
    assert "INSAN_BOYU" in height["what"] and "INSAN_BOYU" in header

    # the error model of sim_konum_paylas: every setting of the card is an option of the script with the same default,
    # and the live state tells the same settings (and the seed, which is no slider)
    position = cards()["konum_kaynagi"]["ayarlar"]
    script = (SIM / "konum_paylas.py").read_text()
    defaults = {
        "hata": konum_paylas.POSITION_ERROR,
        "dolasma": konum_paylas.DRIFT_TIME,
        "guncelleme": konum_paylas.FIX_PERIOD,
        "hiz_gurultusu": konum_paylas.SPEED_NOISE,
    }
    assert set(position) == set(defaults)
    for name, setting in position.items():
        option = {"dolasma": "--hata-suresi"}.get(name, "--" + name.replace("_", "-"))
        assert re.search(rf'"{option}", type=float, default=[A-Z_]+', script), option
        assert setting["default"] == defaults[name] and option in setting["what"], name
    arguments = argparse.Namespace(**defaults, hata_suresi=60.0, seed=None)
    assert set(konum_paylas.settings_of(arguments)) == set(position) | {"tohum"}
    assert position["hata"]["min"] == 0.0

    # the rule of "target" of sim_kutu_paylas: --gorunen, as sim_yon_paylas's
    visible = settings["gorunen_esigi"]
    assert visible["default"] == kutu_paylas.VISIBLE == 0.5 and (visible["min"], visible["max"]) == (0.0, 1.0)
    assert (
        "--gorunen" in visible["what"]
        and '"--gorunen", type=float, default=VISIBLE' in (SIM / "kutu_paylas.py").read_text()
    )


def test_the_routes_are_the_route_files() -> None:
    routes = {path.stem for path in (SIM / "models" / "insan" / "rotalar").glob("*.txt")}
    assert {option["option"] for option in options("rota")} == routes | {"klavye", "dosya"}


def test_the_video_choices_are_those_of_sim_kayit() -> None:
    choices = {kamera_kaydi.STREAM, *kamera_kaydi.SIZES, "tam", "yok"}
    assert {option["option"] for option in options("kayit")} == choices
    record = (SIM / "kayit.py").read_text()
    assert 'arguments.video != "yok"' in record and 'default="yayin"' in record
