"""The values of sim_ortak.py that are also written in other files of tez/sim (the world, the camera model, the
airframe, the plugin of the person): each test reads the other file and finds the same value there."""

import math
import re
import xml.etree.ElementTree
from pathlib import Path

import gercek_degerler
import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent


def world() -> xml.etree.ElementTree.Element:
    return xml.etree.ElementTree.parse(SIM / "worlds" / f"{sim_ortak.WORLD}.sdf").getroot().find("world")


def z_of(pose: str) -> float:
    return float(pose.split()[2])


def test_the_world_file_has_the_names_and_the_hip_height() -> None:
    w = world()
    assert w.get("name") == sim_ortak.WORLD
    actor = w.find("actor")
    assert actor.get("name") == sim_ortak.ACTOR
    assert actor.find("plugin/follow_model").text == sim_ortak.PERSON
    follow = next(model for model in w.findall("model") if model.get("name") == sim_ortak.PERSON)
    # the person stands on the ground at the start: their hip is HIP_HEIGHT above it, in both poses
    assert z_of(actor.findtext("pose")) == sim_ortak.HIP_HEIGHT
    assert z_of(follow.findtext("pose")) == sim_ortak.HIP_HEIGHT


def test_the_camera_model_has_the_link_and_the_sensor() -> None:
    # read as text: the file uses Gazebo's prefix "experimental:", which a plain XML reader does not know
    model = (SIM / "models" / "x500_kamera_35" / "model.sdf").read_text()
    link = re.search(rf'<link name="{sim_ortak.CAMERA}">(.*?)</link>', model, re.DOTALL).group(1)
    assert f'<pose relative_to="{sim_ortak.BODY}">' in link
    assert f'<sensor name="{sim_ortak.CAMERA_SENSOR}" type="camera">' in link


def test_the_follow_mode_of_m15_gets_the_tilt_of_the_camera_and_the_point_sim_yon_paylas_aims_at() -> None:
    airframe = (SIM / "airframes" / "22001_gz_x500_kamera_35").read_text()
    tilt = float(re.search(r"^param set-default -s AF_TRK_ANG (\S+)", airframe, re.MULTILINE).group(1))
    point = float(re.search(r"^param set-default -s AF_TGT_HGT (\S+)", airframe, re.MULTILINE).group(1))
    model = (SIM / "models" / "x500_kamera_35" / "model.sdf").read_text()
    link = re.search(rf'<link name="{sim_ortak.CAMERA}">(.*?)</link>', model, re.DOTALL).group(1)
    pitch = float(re.search(rf'<pose relative_to="{sim_ortak.BODY}">(.*?)</pose>', link).group(1).split()[4])
    assert abs(math.degrees(pitch) - tilt) < 0.01
    # seen_by_camera: the middle of a person of the default height. PX4 is not told another height (INSAN_BOYU):
    # in a real flight the height of the person is not known either, and the follow mode has to bear that.
    assert abs(sim_ortak.PERSON_HEIGHT / 2 - point) < 0.005


def test_the_drone_is_named_as_px4_names_the_model_of_the_airframe() -> None:
    airframe = (SIM / "airframes" / "22001_gz_x500_kamera_35").read_text()
    model = re.search(r"^PX4_SIM_MODEL=\$\{PX4_SIM_MODEL:=(\w+)\}", airframe, re.MULTILINE).group(1)
    assert sim_ortak.DRONE == f"{model}_0"  # PX4 adds "_" and the number of the vehicle (0 for the first)


def test_the_plugin_makes_the_same_topics() -> None:
    plugin = (SIM / "plugins" / "insan_hareket" / "InsanHareket.cpp").read_text()
    for what in ("cmd_vel", "cmd_yon", "rota", "bolum", "boy"):
        # "/model/" + <name of the actor> + "/<what>"
        assert re.search(rf'"/model/" \+ .*\+ "/{what}"', plugin), what
        assert sim_ortak.person_topic(what) == f"/model/{sim_ortak.ACTOR}/{what}"
    # gercek_degerler.py reads "<route> <section or -> %<percent>", "<route> <section or -> başına gidiyor" and
    # "rota yok" from /model/insan/bolum
    assert 'std::string text = "rota yok";' in plugin
    assert 'text = _route_file + " " + (_section.empty() ? "-" : _section)' in plugin
    assert f'(_approach ? std::string(" {gercek_degerler.APPROACH}")' in plugin
    assert ': " %" + std::to_string(' in plugin


def test_the_plugin_has_the_size_of_the_person_of_sim_ortak() -> None:
    """The plugin makes the person (InsanBoyu.hpp), the scripts work with them (sim_ortak.py): the same numbers."""
    header = (SIM / "plugins" / "insan_hareket" / "InsanBoyu.hpp").read_text()

    def constant(name: str) -> float:
        return float(re.search(rf"^constexpr double {name} = (\S+);", header, re.MULTILINE).group(1))

    assert constant("kMeshHeight") == sim_ortak.MESH_HEIGHT
    assert constant("kDefaultHeight") == sim_ortak.PERSON_HEIGHT
    assert constant("kMeshHipHeight") == sim_ortak.HIP_HEIGHT
    assert constant("kMinHeight") <= sim_ortak.PERSON_HEIGHT <= constant("kMaxHeight")
    # the plugin tells the height as a gz.msgs.Double: the scripts listen for that type
    plugin = (SIM / "plugins" / "insan_hareket" / "InsanHareket.cpp").read_text()
    assert "_node.Advertise<gz::msgs::Double>(topic)" in plugin
    for script in ("gercek_degerler.py", "yon_paylas.py", "konum_paylas.py", "kutu_paylas.py"):
        assert 'subscribe(Double, person_topic("boy")' in (SIM / script).read_text(), script
