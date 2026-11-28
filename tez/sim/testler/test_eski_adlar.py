"""The short commands were renamed in Adım 47 (27.11.2026, kararlar.md K11): every short command, and every name
written for one, has "_" between its words and no Turkish letter; the old names have no alias.

This is the only file of tez/ that writes the old names, but for one line: deneme_klasoru.OLD_BLOCK_NAMES (Adım 48)
keeps two of them, as the cards (deneme.yaml) of the trials recorded before the renaming have them. The guard below
looks for them in tez/, TEZ_README.md, spec.md and the steps of tasks.md that were not written before the renaming, so
it also finds an old name that comes in with a commit of a branch that began before Adım 47 (deney/m06-kayit,
deney/m06-sim-kutu ...). The history stays as it was written: the steps of tasks.md up to Adım 43, Adım 47 itself (it
lists the old names) and planning/requirements.md are not looked at.
"""

import re
from pathlib import Path

import pytest
from test_komutlar import COMMANDS, NAMES, command_of, links, made_up_repo_to_set_up, set_up, stub

import deneme_klasoru
import sim_ortak

REPO = Path(sim_ortak.__file__).resolve().parents[2]
SPEC = REPO / "agent-os" / "specs" / "2026-11-16-m06-sim-v2"
# old name -> new name, the commands of this branch
RENAMED = {
    "sim-rota": "sim_rota",
    "sim-dur": "sim_dur",
    "sim-yon": "sim_yon_paylas",
    "sim-konum": "sim_konum_paylas",
    "sim-kare": "sim_kare",
    "sim-kayit": "sim_kayit",
    "sim-test": "sim_test",
    "sim-kur": "sim_kur",
}
# Names of branches that began before the renaming (deney/m06-sim-kutu; the drafts of the Vision chain): renamed
# when their commits come over, so they are looked for too
RENAMED_ELSEWHERE = {"sim-kutu": "sim_kutu_paylas", "vision-zinciri": "vision_zinciri", "vision-ayar": "vision_ayar"}
OLD = {**RENAMED, **RENAMED_ELSEWHERE}
# an old name as a word of its own: not a part of a longer name ("sim-testi", "m06-sim-rota-x")
OLD_NAME = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, OLD)) + r")(?![\w-])")
LAST_STEP_BEFORE = 43  # the last step of tasks.md written before the renaming
RENAMING_STEP = 47
CACHES = {"__pycache__", ".pytest_cache", ".ruff_cache"}
# The one line of tez/ that must write old names (the card reader gives them the new ones): not looked at by the guard
KEPT_FILE = Path(deneme_klasoru.__file__).resolve()
KEPT_LINE = re.compile(r"(?m)^OLD_BLOCK_NAMES = \{.*\}$")


def test_the_short_commands_have_underscores_and_no_turkish_letters():
    assert NAMES, COMMANDS
    for name in NAMES:
        assert re.fullmatch(r"[a-z0-9]+(_[a-z0-9]+)*", name), name
    assert set(RENAMED.values()) <= set(NAMES)
    assert not set(OLD) & set(NAMES)


def test_kur_sh_removes_the_links_of_the_old_names_and_links_the_new_ones(tmp_path):
    """The links that kur.sh made before the renaming show files that are gone: they are removed. An old name that
    shows a file that is there (another clone, still on an older branch) is not of this repository: left alone."""
    repo = made_up_repo_to_set_up(tmp_path)
    bin_folder = tmp_path / "home" / ".local" / "bin"
    bin_folder.mkdir(parents=True)
    other = stub(tmp_path / "other_clone" / "tez" / "sim" / "komutlar" / "sim-test", "exit 0")
    for old in RENAMED:
        (bin_folder / old).symlink_to(other if old == "sim-test" else command_of(repo, old))
    first = set_up(repo, tmp_path)
    assert first.returncode == 0, first.stdout + first.stderr
    expected = {name: str(command_of(repo, name)) for name in NAMES} | {"sim-test": str(other)}
    assert links(bin_folder) == expected
    for old in RENAMED:
        removed = f"kısa komut silindi: {old} (gösterdiği dosya artık yok)\n"
        assert (removed in first.stdout) == (old != "sim-test"), old
    assert f"--help): {' '.join(NAMES)}\n" in first.stdout
    second = set_up(repo, tmp_path)
    assert links(bin_folder) == expected
    assert "silindi" not in second.stdout


def files_to_look_at() -> list[Path]:
    files = [
        path
        for path in sorted((REPO / "tez").rglob("*"))
        if path.is_file() and not CACHES & set(path.relative_to(REPO).parts) and path != Path(__file__).resolve()
    ]
    return [*files, REPO / "TEZ_README.md", SPEC / "spec.md"]


def steps_after_the_renaming(tasks: str) -> list[tuple[int, str]]:
    """The text of tasks.md without the steps up to LAST_STEP_BEFORE and without RENAMING_STEP, as (line number of
    its first line, text) pieces."""
    pieces = []
    line = 1
    for part in re.split(r"(?m)^(?=## Adım \d)", tasks):
        number = re.match(r"## Adım (\d+)", part)
        if not number or (int(number.group(1)) > LAST_STEP_BEFORE and int(number.group(1)) != RENAMING_STEP):
            pieces.append((line, part))
        line += part.count("\n")
    return pieces


def old_names_in(text: str, first_line: int, where: str) -> list[str]:
    """Each old name in text as "<where>:<line>: <old> -> <new>"; text begins on line first_line of the file."""
    found = []
    for hit in OLD_NAME.finditer(text):
        line = first_line + text.count("\n", 0, hit.start())
        old = hit.group(1)
        found.append(f"{where}:{line}: {old} -> {OLD[old]}")
    return found


def test_no_old_name_is_written_in_the_repository():
    found = []
    for path in files_to_look_at():
        # the binary files too (the textures of the ground); an old name is ASCII and found in them as well
        text = path.read_text(encoding="utf-8", errors="replace")
        if path.resolve() == KEPT_FILE:
            text = KEPT_LINE.sub("", text)
        found += old_names_in(text, 1, str(path.relative_to(REPO)))
    tasks = SPEC / "tasks.md"
    for first_line, text in steps_after_the_renaming(tasks.read_text(encoding="utf-8")):
        found += old_names_in(text, first_line, str(tasks.relative_to(REPO)))
    assert found == [], "eski ad (yenisiyle değiştirin):\n" + "\n".join(found)


def test_the_card_reader_keeps_only_old_names_of_the_renaming_and_only_on_its_one_line():
    assert deneme_klasoru.OLD_BLOCK_NAMES
    assert deneme_klasoru.OLD_BLOCK_NAMES.items() <= RENAMED.items()
    lines = KEPT_FILE.read_text(encoding="utf-8").splitlines()
    assert [line for line in lines if OLD_NAME.search(line)] == KEPT_LINE.findall("\n".join(lines))
    assert len(KEPT_LINE.findall("\n".join(lines))) == 1


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("`sim-yon` ve sim-konum'u", ["sim-yon", "sim-konum"]),
        ("sim-kutu --help; vision-zinciri", ["sim-kutu", "vision-zinciri"]),
        ("sim-testi, m06-sim-rota, sim-kur-x, sim_rota, ozellik/m06-sim-v2, sim-ac", []),
    ],
)
def test_the_guard_finds_an_old_name_only_as_a_word_of_its_own(text, found):
    assert [hit.group(1) for hit in OLD_NAME.finditer(text)] == found


def test_the_guard_skips_the_history_of_tasks_md_only():
    tasks = (
        "# m06\nsim-yon\n## Adım\n## Adım 3 x\nsim-yon\n## Adım 43 — a\nsim-dur\n## Adım 44 — b\nsim-kare\n"
        "## Adım 47 — c\nsim-kur\n## Adım 48\nsim-test\n"
    )
    found = [hit for line, text in steps_after_the_renaming(tasks) for hit in old_names_in(text, line, "t")]
    assert found == ["t:2: sim-yon -> sim_yon_paylas", "t:9: sim-kare -> sim_kare", "t:13: sim-test -> sim_test"]


def test_what_the_scripts_show_says_gecikme_not_yas():
    """K13 (28.11): the age of a message is its delay, "gecikme", in what a person reads; rv's D5 found two "yaş"
    left after Adım 51i. Column and key names (yas_ms, yas_ortanca_ms) stay as they are: written as yas, not yaş."""
    found = [
        f"{path.name}:{number}"
        for path in sorted((REPO / "tez" / "sim").glob("*.py"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if re.search(r"(?i)\byaş", line)
    ]
    assert found == []
