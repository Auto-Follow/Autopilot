#!/usr/bin/env python3
"""Makes the person's animations (models/insan/meshes/*_adjusted.dae) out of the ones of the Gazebo Fuel model "actor"
(Mingfei, CC BY 4.0), so that Gazebo draws them without gliding or sinking. The files are in the repository: this is
needed only to make them again or to add another movement. The commands are in models/insan/KAYNAK.md.

1. The walk and run cycles begin in mid-stride, so a person setting off from standing started in a frozen lunge. The
   copy starts at another frame, where the feet pass each other.
2. The hips travel ~9 % further per cycle than the legs step (the motion capture was retargeted to a skeleton with
   other proportions). Gazebo moves the actor by the hip travel, so the planted foot slid forward ~0.12-0.2 m/s at
   1.4 m/s. The copy scales the hip travel to the real stride.
3. Gazebo does not play the root bone (Hips) as written (gz-sim 8.15: SceneManager.cc ActorAnimationAt, RenderUtil.cc
   UpdateAnimation): its translation is dropped, the actor stands on its trajectory pose instead, and when a plugin
   plays the animation (AnimationName / AnimationTime components) its rotation is the bind pose as well. So the hips
   never rose, fell or shifted over the planted foot: standing, the soles were 4-5 cm in the ground; walking, the
   planted foot went up to 5 cm into the ground and the body tipped 13 deg from side to side. bake_root moves the
   root's rotation and its sideways and vertical motion into its child bones and leaves the root the bind rotation:
   both ways draw the pose as written, with the soles on the ground when the actor's pose is at HIP_HEIGHT_M. The root
   keeps its translation channel: InsanHareket advances the animation by its forward travel.

    python3 tez/sim/araclar/animasyon.py <source.dae> <target.dae> <skin.dae> <offset_m> <stride_scale> <ground>

offset_m: hip travel [m] from the first frame to the new first frame (0: the cycle as it is); stride_scale: factor on
the hip travel; skin.dae: the mesh the actor wears; ground: her_kare (the lowest point on the ground in every frame:
standing and walking always have a foot down) or temas (the written rise and fall kept, shifted so the foot-down frames
are on the ground: a runner leaves it). The new first frame's predecessors move to the end, their hip translation
advanced by one cycle so that it keeps growing.
"""

import re
import sys
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass

import numpy as np

ROOT = "Hips"
HIP_HEIGHT_M = 1.0  # [m] the z of the actor in duz_alan.sdf: bake_root puts the soles on the ground at it
CONTACT_BAND_M = 0.015  # [m] temas: a frame within this of the lowest frame has a foot down (run: 0.3-0.5 cm apart)
GROUND_MODES = ("her_kare", "temas")
PATHS = ("script", "plugin")  # how Gazebo plays the root bone: <script> trajectories / a plugin's components
_ANY = "{*}"  # any XML namespace (COLLADA 1.4.1 files declare one)


def _floats(text: str) -> list[float]:
    return [float(v) for v in text.split()]


def _fmt(values: list[float]) -> str:
    return " ".join(f"{v:.6g}" for v in values)


def _hips(dae: str) -> tuple[list[float], list[float]]:
    """Key times [s] and hip x translation [m] of the root bone's animation channel."""
    root = re.search(r'<animation id="[^"]*">(?:(?!</animation>).)*target="' + ROOT + r'/transform"', dae, re.S)
    if root is None:
        raise ValueError(f"animasyonda kalça ({ROOT}) kanalı yok: kalça hızı ve döngü okunamaz")
    arrays = re.findall(r'<float_array id="[^"]+" count="(\d+)">([^<]*)</float_array>', root.group(0))
    n = int(arrays[0][0])
    hips = _floats(arrays[1][1])
    return _floats(arrays[0][1]), [hips[16 * i + 3] for i in range(n)]


def hip_speed_mps(dae: str) -> float:
    """[m/s] hip travel per second of animation time (first to last key frame)."""
    times, x = _hips(dae)
    return (x[-1] - x[0]) / (times[-1] - times[0])


def cycle_s(dae: str) -> float:
    """[s] length of one animation cycle: the last key time (a looping animation starts again after it)."""
    return _hips(dae)[0][-1]


def retime(dae: str, offset_m: float, stride_scale: float = 1.0) -> str:
    _, x = _hips(dae)
    n = len(x)
    k0 = min(range(n), key=lambda i: abs(x[i] - x[0] - offset_m))
    # The loop closes from the last frame back to the first: one cycle further plus one frame of travel
    cycle = x[-1] - x[0] + (x[-1] - x[0]) / (n - 1)
    order = list(range(k0, n)) + list(range(k0))

    def reorder(match: re.Match) -> str:
        count, values = int(match.group(2)), _floats(match.group(3))
        if count == n:  # key times stay as they are
            return match.group(0)
        if count != 16 * n:
            raise ValueError(f"animasyonda beklenmeyen dizi boyu {count} ({n} kare)")
        frames = [values[16 * i : 16 * i + 16] for i in order]
        if match.group(1).find(f"_{ROOT}_") >= 0:
            for j, i in enumerate(order):
                frames[j][3] = x[0] + stride_scale * (frames[j][3] + (cycle if i < k0 else 0.0) - x[k0])
        return (
            f'<float_array id="{match.group(1)}" count="{count}">{_fmt([v for f in frames for v in f])}</float_array>'
        )

    def channel(match: re.Match) -> str:
        return re.sub(r'<float_array id="([^"]+)" count="(\d+)">([^<]*)</float_array>', reorder, match.group(0))

    lib = re.search(r"<library_animations>.*?</library_animations>", dae, re.S)
    body = re.sub(r'<animation id="[^"]*">.*?</animation>', channel, lib.group(0), flags=re.S)
    return dae[: lib.start()] + body + dae[lib.end() :]


# --- the mesh as Gazebo draws it -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Skin:
    """The actor's mesh and skeleton (COLLADA skin controller), enough to pose it like Gazebo does."""

    parent: dict[str, str | None]  # joint -> parent joint, parents first (the scene's order)
    bind: dict[str, np.ndarray]  # joint -> its 4x4 local transform in the scene (the bind pose)
    joints: tuple[str, ...]  # the skin controller's joint order
    inverse_bind: np.ndarray  # (joints, 4, 4)
    weights: np.ndarray  # (vertices, joints), every row sums to 1
    vertices: np.ndarray  # (vertices, 4) homogeneous, bind shape matrix applied


def _matrix(values: list[float]) -> np.ndarray:
    return np.array(values, float).reshape(4, 4)  # COLLADA writes matrices row by row


def read_skin(dae: str) -> Skin:
    """The skeleton (joint nodes of the visual scene), skin controller and vertex positions of a COLLADA mesh."""
    doc = ElementTree.fromstring(dae)
    parent: dict[str, str | None] = {}
    bind: dict[str, np.ndarray] = {}

    def walk(node: ElementTree.Element, up: str | None) -> None:
        if node.get("type") == "JOINT":
            name = node.get("id")
            found = node.find(f"{_ANY}matrix")
            if found is None:
                raise ValueError(f"deri: {name} kemiğinin dönüşümü <matrix> olarak yazılmamış")
            parent[name], bind[name], up = up, _matrix(_floats(found.text)), name
        for child in node.findall(f"{_ANY}node"):
            walk(child, up)

    for node in doc.iterfind(f"{_ANY}library_visual_scenes/{_ANY}visual_scene/{_ANY}node"):
        walk(node, None)
    skin = doc.find(f"{_ANY}library_controllers/{_ANY}controller/{_ANY}skin")
    if skin is None or ROOT not in bind:
        raise ValueError(f"deri: iskeletli (skin controller, kök {ROOT}) bir insan modeli değil")
    sources = {s.get("id"): s for s in skin.iterfind(f"{_ANY}source")}

    def source(where: str, semantic: str) -> ElementTree.Element:
        found = skin.find(f"{_ANY}{where}/{_ANY}input[@semantic='{semantic}']")
        return sources[found.get("source").lstrip("#")]

    joints = tuple(source("joints", "JOINT").find(f"{_ANY}Name_array").text.split())
    inverse_bind = np.array(_floats(source("joints", "INV_BIND_MATRIX").find(f"{_ANY}float_array").text))
    weight_values = np.array(_floats(source("vertex_weights", "WEIGHT").find(f"{_ANY}float_array").text))
    table = skin.find(f"{_ANY}vertex_weights")
    counts = np.array(table.find(f"{_ANY}vcount").text.split(), int)
    pairs = np.array(table.find(f"{_ANY}v").text.split(), int).reshape(-1, 2)  # (joint, weight) per influence
    geometry = doc.find(f"{_ANY}library_geometries/{_ANY}geometry[@id='{skin.get('source').lstrip('#')}']/{_ANY}mesh")
    positions = geometry.find(f"{_ANY}vertices/{_ANY}input[@semantic='POSITION']").get("source").lstrip("#")
    xyz = np.array(_floats(geometry.find(f"{_ANY}source[@id='{positions}']/{_ANY}float_array").text)).reshape(-1, 3)
    weights = np.zeros((len(xyz), len(joints)))
    np.add.at(weights, (np.repeat(np.arange(len(xyz)), counts), pairs[:, 0]), weight_values[pairs[:, 1]])
    shape = _matrix(_floats(skin.find(f"{_ANY}bind_shape_matrix").text))
    return Skin(
        parent=parent,
        bind=bind,
        joints=joints,
        inverse_bind=inverse_bind.reshape(-1, 4, 4),
        weights=weights / weights.sum(axis=1, keepdims=True),
        vertices=np.c_[xyz, np.ones(len(xyz))] @ shape.T,
    )


def _channels(dae: str) -> dict[str, np.ndarray]:
    """joint -> (key frames, 4, 4) local transforms of its animation channel."""
    out = {}
    for block in re.findall(r'<animation id="[^"]*">.*?</animation>', dae, re.S):
        target = re.search(r'target="([^"/]+)/transform"', block)
        arrays = re.findall(r'<float_array id="[^"]+" count="\d+">([^<]*)</float_array>', block)
        if target is not None and len(arrays) >= 2:
            out[target.group(1)] = np.array(_floats(arrays[1])).reshape(-1, 4, 4)
    if ROOT not in out:
        raise ValueError(f"animasyonda kalça ({ROOT}) kanalı yok")
    return out


def _pose(skin: Skin, channels: dict[str, np.ndarray], roots: np.ndarray) -> np.ndarray:
    """(frames, vertices, 3) [m] skinned mesh in the skeleton's frame, the root bone's local transform given."""
    out = np.empty((len(roots), len(skin.vertices), 3))
    for k, root in enumerate(roots):
        world: dict[str, np.ndarray] = {}
        for joint, up in skin.parent.items():
            local = root if joint == ROOT else channels[joint][k] if joint in channels else skin.bind[joint]
            world[joint] = local if up is None else world[up] @ local
        bones = np.stack([world[j] @ skin.inverse_bind[i] for i, j in enumerate(skin.joints)])
        out[k] = np.einsum("vab,vb->va", np.einsum("vj,jab->vab", skin.weights, bones[:, :3]), skin.vertices)
    return out


def posed_vertices(skin: Skin, dae: str, path: str, height: float = HIP_HEIGHT_M) -> np.ndarray:
    """(frames, vertices, 3) [m] the mesh as Gazebo draws the animation's key frames, in the actor's frame on a
    trajectory pose at `height` (x forward, y left, z up from the ground): the root bone without its translation and,
    in the plugin's path, in its bind pose (gz-sim 8.15: SceneManager.cc ActorAnimationAt zeroes the translation;
    RenderUtil.cc gives the root weight 0 and, with AnimationName / AnimationTime, the skeleton's root transform)."""
    channels = _channels(dae)
    if path == "script":
        roots = channels[ROOT].copy()
        roots[:, :3, 3] = 0.0
    elif path == "plugin":
        roots = np.repeat(skin.bind[ROOT][None], len(channels[ROOT]), axis=0)
    else:
        raise ValueError(f"yol: {' / '.join(PATHS)} olmalı, gelen: {path!r}")
    out = _pose(skin, channels, roots)
    out[..., 2] += height
    return out


def sole_heights(skin: Skin, dae: str, path: str, height: float = HIP_HEIGHT_M) -> np.ndarray:
    """[m] height of the mesh's lowest point above the ground in every key frame (posed_vertices)."""
    return posed_vertices(skin, dae, path, height)[..., 2].min(axis=1)


def contact_level(sole: np.ndarray, band: float = CONTACT_BAND_M) -> float:
    """[m] mean of the lowest point of every foot-down stretch: the frames within `band` of the lowest frame, a stretch
    over the loop's end joined to the one at its start."""
    down = np.flatnonzero(sole < sole.min() + band)
    stretches = np.split(down, np.flatnonzero(np.diff(down) > 1) + 1)
    if len(stretches) > 1 and stretches[0][0] == 0 and stretches[-1][-1] == len(sole) - 1:
        stretches = [np.concatenate([stretches[-1], stretches[0]]), *stretches[1:-1]]
    return float(np.mean([sole[s].min() for s in stretches]))


def bake_root(dae: str, skin: Skin, ground: str, height: float = HIP_HEIGHT_M) -> str:
    """The animation with the root bone's rotation, sideways and vertical motion moved into its child bones, so that
    Gazebo draws the written pose in both paths (posed_vertices) with the soles on the ground at `height`: the root
    keeps the skin's bind rotation and its translation channel (forward travel: interpolate_x, hip_speed_mps). Sideways
    the hips move as written around the trajectory line (the cycle's mean); vertically per `ground` (GROUND_MODES)."""
    if ground not in GROUND_MODES:
        raise ValueError(f"zemin: {' / '.join(GROUND_MODES)} olmalı, gelen: {ground!r}")
    channels = _channels(dae)
    children = [joint for joint, up in skin.parent.items() if up == ROOT]
    missing = [joint for joint in children if joint not in channels]
    if missing:
        raise ValueError(f"animasyonda {', '.join(missing)} kanalı yok: kalçanın hareketi çocuk kemiklere taşınamaz")
    root = channels[ROOT]
    upright = root.copy()
    upright[:, :3, 3] = 0.0
    below = _pose(skin, channels, upright)[..., 2].min(axis=1)  # [m] lowest point under the hips (negative)
    if ground == "her_kare":
        lift = -height - below
    else:
        lift = root[:, 2, 3] - contact_level(root[:, 2, 3] + below) - height
    moved = upright.copy()
    moved[:, 1, 3] = root[:, 1, 3] - root[:, 1, 3].mean()
    moved[:, 2, 3] = lift
    rotation = skin.bind[ROOT].copy()
    rotation[:3, 3] = 0.0
    baked = {joint: np.linalg.inv(rotation) @ moved @ channels[joint] for joint in children}
    baked[ROOT] = root.copy()
    baked[ROOT][:, :3, :3] = rotation[:3, :3]

    def channel(match: re.Match) -> str:
        block = match.group(0)
        target = re.search(r'target="([^"/]+)/transform"', block)
        if target is None or target.group(1) not in baked:
            return block
        values = _fmt(baked[target.group(1)].ravel().tolist())
        arrays = list(re.finditer(r'(<float_array id="[^"]+" count="\d+">)[^<]*(</float_array>)', block))
        out = arrays[1]
        return block[: out.start()] + out.group(1) + values + out.group(2) + block[out.end() :]

    return re.sub(r'<animation id="[^"]*">.*?</animation>', channel, dae, flags=re.S)


def main(argv: list[str]) -> None:
    if len(argv) != 7:
        sys.exit(__doc__)
    src, dst, skin_path, offset, scale, ground = argv[1:]
    with open(src, encoding="utf-8") as f:
        text = f.read()
    with open(skin_path, encoding="utf-8") as f:
        skin = read_skin(f.read())
    out = bake_root(retime(text, float(offset), float(scale)), skin, ground)
    with open(dst, "w", encoding="utf-8") as f:
        f.write(out)


if __name__ == "__main__":
    main(sys.argv)
