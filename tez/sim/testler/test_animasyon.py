"""araclar/animasyon.py, which made the person's animations: the cycle that starts with the feet together, the hip
travel that fits the legs, the root bone's motion carried by its child bones; and the files in the repository, which
are what it makes out of the source."""

import re
import sys
from pathlib import Path

import numpy as np
import pytest

SIM = Path(__file__).resolve().parents[1]
MESHES = SIM / "models/insan/meshes"
sys.path.insert(0, str(SIM / "araclar"))
import animasyon  # noqa: E402

FRAMES = 5


def channel(name: str, xs: list[float]) -> str:
    mats = " ".join(f"1 0 0 {x} 0 1 0 0 0 0 1 1 0 0 0 1" for x in xs)
    arr = f"_t_{name}_pose_matrix"
    return (
        f'<animation id="{arr}"><source><float_array id="{arr}-input-array" count="{FRAMES}">0 1 2 3 4</float_array>'
        f'</source><source><float_array id="{arr}-output-array" count="{16 * FRAMES}">{mats}</float_array></source>'
        f'<channel target="{name}/transform"/></animation>'
    )


def dae() -> str:
    hips = channel("Hips", [0.0, 0.1, 0.2, 0.3, 0.4])  # 0.1 m of hip travel per frame
    leg = channel("LeftLeg", [5.0, 6.0, 7.0, 8.0, 9.0])  # a constant offset per frame, not travel
    return f"<COLLADA><library_animations>{hips}{leg}</library_animations></COLLADA>"


def x_of(text: str, name: str) -> list[float]:
    arr = re.search(rf'id="_t_{name}_pose_matrix-output-array" count="\d+">([^<]*)<', text).group(1).split()
    return [float(arr[16 * i + 3]) for i in range(FRAMES)]


def test_starts_at_the_chosen_frame_and_keeps_moving_forward() -> None:
    out = animasyon.retime(dae(), 0.2)
    assert x_of(out, "Hips") == [0.0, 0.1, 0.2, 0.3, 0.4]  # 0.2,0.3,0.4 then 0.0+0.5, 0.1+0.5, shifted to start at 0
    assert x_of(out, "LeftLeg") == [7.0, 8.0, 9.0, 5.0, 6.0]  # other bones only change order
    assert "0 1 2 3 4" in out  # key times unchanged


def test_stride_scale_shortens_the_hip_travel() -> None:
    out = animasyon.retime(dae(), 0.2, stride_scale=0.5)
    assert x_of(out, "Hips") == [0.0, 0.05, 0.1, 0.15, 0.2]
    assert x_of(out, "LeftLeg") == [7.0, 8.0, 9.0, 5.0, 6.0]  # only the hips carry the travel


def test_zero_offset_changes_nothing() -> None:
    assert x_of(animasyon.retime(dae(), 0.0), "LeftLeg") == [5.0, 6.0, 7.0, 8.0, 9.0]


def test_hip_speed_is_the_hip_travel_per_second_of_the_animation() -> None:
    # dae(): 0.1 m of hip travel per frame, key times 0..4 s
    assert animasyon.hip_speed_mps(dae()) == pytest.approx(0.1)
    assert animasyon.cycle_s(dae()) == pytest.approx(4.0)


def test_without_a_hip_channel_the_error_says_so_in_turkish() -> None:
    leg_only = f"<COLLADA><library_animations>{channel('LeftLeg', [0, 1, 2, 3, 4])}</library_animations></COLLADA>"
    with pytest.raises(ValueError, match="kalça"):
        animasyon.hip_speed_mps(leg_only)
    with pytest.raises(ValueError, match="kalça"):
        animasyon.retime(leg_only, 0.2)


# --- the root bone as Gazebo draws it ---------------------------------------------------------------------------------
# A three-bone person: Hips (root) with the Mingfei actor's bind rotation (local y up), a leg ending 1 m below the
# hips (the sole vertex) and a back ending 0.6 m above them (the head vertex).

BIND = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)  # local x -> world y, y -> z, z -> x
LEG = np.array([[1, 0, 0, 0], [0, 1, 0, -1.0], [0, 0, 1, 0], [0, 0, 0, 1]], float)
BACK = np.array([[1, 0, 0, 0], [0, 1, 0, 0.6], [0, 0, 1, 0], [0, 0, 0, 1]], float)
SOLE, HEAD = (0.0, 0.0, -1.0), (0.0, 0.0, 0.6)  # bind pose, world (x forward, y left, z up)


def _floats(m: np.ndarray) -> str:
    return " ".join(f"{v:.9g}" for v in np.asarray(m).ravel())


def skin_dae() -> str:
    inverse_bind = [np.linalg.inv(BIND), np.linalg.inv(BIND @ LEG), np.linalg.inv(BIND @ BACK)]
    return f"""<?xml version="1.0" encoding="utf-8"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
  <library_geometries><geometry id="m-mesh"><mesh>
    <source id="m-pos"><float_array id="m-pos-array" count="9">{_floats([SOLE, HEAD, (0, 0, 0)])}</float_array></source>
    <vertices id="m-verts"><input semantic="POSITION" source="#m-pos"/></vertices>
  </mesh></geometry></library_geometries>
  <library_controllers><controller id="c"><skin source="#m-mesh">
    <bind_shape_matrix>{_floats(np.eye(4))}</bind_shape_matrix>
    <source id="c-j"><Name_array id="c-j-array" count="3">Hips Leg Back</Name_array></source>
    <source id="c-b"><float_array id="c-b-array" count="48">{_floats(inverse_bind)}</float_array></source>
    <source id="c-w"><float_array id="c-w-array" count="1">1</float_array></source>
    <joints><input semantic="JOINT" source="#c-j"/><input semantic="INV_BIND_MATRIX" source="#c-b"/></joints>
    <vertex_weights count="3"><input semantic="JOINT" source="#c-j" offset="0"/>
      <input semantic="WEIGHT" source="#c-w" offset="1"/><vcount>1 1 1</vcount><v>1 0 2 0 0 0</v></vertex_weights>
  </skin></controller></library_controllers>
  <library_visual_scenes><visual_scene id="S"><node id="armature" type="NODE">
    <node id="Hips" name="Hips" sid="Hips" type="JOINT"><matrix sid="transform">{_floats(BIND)}</matrix>
      <node id="Leg" name="Leg" sid="Leg" type="JOINT"><matrix sid="transform">{_floats(LEG)}</matrix></node>
      <node id="Back" name="Back" sid="Back" type="JOINT"><matrix sid="transform">{_floats(BACK)}</matrix></node>
    </node></node>
    <node id="human" type="NODE"><instance_controller url="#c"><skeleton>#Hips</skeleton></instance_controller></node>
  </visual_scene></library_visual_scenes>
</COLLADA>"""


def roll(angle: float) -> np.ndarray:
    """4x4 rotation about the world x axis (forward): the pelvis tilting sideways."""
    c, s = np.cos(angle), np.sin(angle)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]], float)


def animated(hip_z: list[float], hip_y: list[float], tilt: list[float]) -> tuple[str, list[np.ndarray]]:
    """An animation of the three bones (as the Mingfei DAEs write it) and its root matrices: the hips travel 0.1 m
    forward per frame, rise, fall and shift sideways and the pelvis tilts; the back leans against the pelvis."""
    roots, blocks = [], []
    for k, (z, y, a) in enumerate(zip(hip_z, hip_y, tilt, strict=True)):
        m = roll(a) @ BIND
        m[:3, 3] = (0.1 * k, y, z)
        roots.append(m)
    n = len(roots)
    lean = [BACK @ roll(-a) for a in tilt]  # the trunk stays upright over the tilting pelvis (as people do)
    for name, mats in (("Hips", roots), ("Leg", [LEG] * n), ("Back", lean)):
        arr = f"_t_{name}_pose_matrix"
        blocks.append(
            f'<animation id="{arr}"><source><float_array id="{arr}-input-array" count="{n}">'
            f"{_floats(np.arange(n) / 24)}</float_array></source><source>"
            f'<float_array id="{arr}-output-array" count="{16 * n}">{_floats(mats)}</float_array></source>'
            f'<channel target="{name}/transform"/></animation>'
        )
    return f"<COLLADA><library_animations>{''.join(blocks)}</library_animations></COLLADA>", roots


def authored(roots: list[np.ndarray], tilt: list[float], point: str) -> np.ndarray:
    """(frames, 3) world position of the sole or head vertex with the root as the animation writes it."""
    child, end = (LEG, (0, 0, 0, 1)) if point == "sole" else (BACK, (0, 0, 0, 1))
    out = []
    for m, a in zip(roots, tilt, strict=True):
        local = child if point == "sole" else BACK @ roll(-a)
        out.append((m @ local @ np.array(end, float))[:3])
    return np.array(out)


HIP_Z = [1.03, 1.05, 1.07, 1.05, 1.03, 1.04]  # [m] the hips rise and fall (the 1 m leg's sole 3-7 cm above z = 0)
HIP_Y = [0.02, 0.04, 0.02, -0.02, -0.04, -0.02]  # [m] the hips shift over the planted foot
TILT = [0.0, 0.05, 0.1, 0.05, -0.05, -0.1]  # [rad] pelvic list


def test_baked_copy_draws_the_authored_pose_in_both_gazebo_paths() -> None:
    """Gazebo drops the root bone's translation (script path) and also its rotation (plugin path: bind pose).
    The baked copy carries both in the child bones: the two paths draw the same pose, the sole on the ground in every
    frame (her_kare) on a trajectory pose at HIP_HEIGHT_M, the hips shifting sideways and the pelvis tilting as
    authored. The source as Gazebo draws it is wrong in both ways (the test sees the bug)."""
    skin = animasyon.read_skin(skin_dae())
    source, roots = animated(HIP_Z, HIP_Y, TILT)
    copy = animasyon.bake_root(source, skin, "her_kare")
    h = animasyon.HIP_HEIGHT_M
    script, plugin = (animasyon.posed_vertices(skin, copy, path, h) for path in ("script", "plugin"))
    assert np.allclose(script, plugin, atol=1e-6)
    assert np.allclose(script[:, 0, 2], 0.0, atol=1e-6)  # sole vertex on the ground in every frame
    head = authored(roots, TILT, "head")
    expected_y = head[:, 1] - np.mean(HIP_Y)  # sideways as authored, around the trajectory line
    assert np.allclose(script[:, 1, 1], expected_y, atol=1e-6)
    hip_to_head = head[:, 2] - authored(roots, TILT, "sole")[:, 2]  # the body's height above the planted sole
    assert np.allclose(script[:, 1, 2] - script[:, 0, 2], hip_to_head, atol=1e-6)
    for path in animasyon.PATHS:  # unbaked: no sideways shift (script) / the body tipping over the frozen pelvis
        before = animasyon.posed_vertices(skin, source, path, h)
        assert np.abs(before[:, 1, 1] - expected_y).max() > 0.02


def test_bake_keeps_the_hip_travel_the_plugin_and_interpolate_x_use() -> None:
    skin = animasyon.read_skin(skin_dae())
    source, _ = animated(HIP_Z, HIP_Y, TILT)
    copy = animasyon.bake_root(source, skin, "her_kare")
    assert animasyon.hip_speed_mps(copy) == pytest.approx(animasyon.hip_speed_mps(source))
    assert animasyon.cycle_s(copy) == pytest.approx(animasyon.cycle_s(source))


def test_contact_mode_keeps_the_flight_of_a_run() -> None:
    """temas: the authored rise and fall stay (a runner leaves the ground); the frames with a foot down are on it."""
    skin = animasyon.read_skin(skin_dae())
    z = [1.02, 1.02, 1.07, 1.12, 1.07, 1.02]  # floor 2 cm below z = 0, 10 cm of flight
    source, _ = animated(z, [0.0] * 6, [0.0] * 6)
    copy = animasyon.bake_root(source, skin, "temas")
    sole = animasyon.sole_heights(skin, copy, "plugin", animasyon.HIP_HEIGHT_M)
    assert sole == pytest.approx([0.0, 0.0, 0.05, 0.10, 0.05, 0.0], abs=1e-6)
    with pytest.raises(ValueError, match="zemin"):
        animasyon.bake_root(source, skin, "yok")


@pytest.mark.parametrize(("name", "ground"), [("stand", "her_kare"), ("walk", "her_kare"), ("run", "temas")])
def test_the_files_in_the_repository_stand_on_the_ground(name: str, ground: str) -> None:
    """The sole is within 1 cm of the ground in every frame of standing and walking (always a foot down) and in the
    foot-down frames of the run, drawn the same by a <script> and by a plugin; the hip travel and the cycle are the ones
    InsanHareket.cpp plays them with (kWalkHipSpeed, kWalkCycle, ...)."""
    skin = animasyon.read_skin((MESHES / "walk.dae").read_text(encoding="utf-8"))
    text = (MESHES / f"{name}_adjusted.dae").read_text(encoding="utf-8")
    script, plugin = (animasyon.sole_heights(skin, text, path) for path in animasyon.PATHS)
    assert np.allclose(script, plugin, atol=1e-3)
    if ground == "her_kare":
        assert np.abs(script).max() <= 0.01
    else:
        assert script.min() >= -0.01
        assert animasyon.contact_level(script) == pytest.approx(0.0, abs=0.01)
    if name != "stand":
        code = (SIM / "plugins/insan_hareket/InsanHareket.cpp").read_text(encoding="utf-8")
        speed, cycle = (
            float(re.search(rf"k{name.capitalize()}{what} = ([\d.]+);", code).group(1))
            for what in ("HipSpeed", "Cycle")
        )
        assert animasyon.hip_speed_mps(text) == pytest.approx(speed, abs=1e-4)
        assert animasyon.cycle_s(text) == pytest.approx(cycle, abs=1e-3)


def test_the_walk_in_the_repository_is_what_the_tool_makes(tmp_path: Path) -> None:
    """Byte for byte, with the command of KAYNAK.md (walk.dae is the only source in the repository)."""
    source, made = MESHES / "walk.dae", tmp_path / "walk.dae"
    animasyon.main(["animasyon.py", str(source), str(made), str(source), "0.37", "0.91", "her_kare"])
    assert made.read_bytes() == (MESHES / "walk_adjusted.dae").read_bytes()
