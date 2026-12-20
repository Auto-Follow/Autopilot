"""The words a person must not read in what the simulation shows (m06 naming spec, acceptance criterion 1).

What a person reads: the strings the scripts print, raise or give argparse (sentences: a string with a space in it;
a string without one is a name, a key or a path, and names are not this test's matter), the skip reasons of the tests
(sim_test shows them), the echo lines of the shell scripts, the values of the block cards (tez/sim/bloklar, the
interface shows them), the strings of the Gazebo plugins (their messages in the terminal of the sim), TEZ_README.md and
the source notes of the models. Comments and docstrings are read by developers only: not looked at here. The m06
simulation spec, public with the repository, is looked at for personal paths (its tasks.md is not: written by the main
session of the naming spec).

Each word below has the text that replaces it in the decisions of the naming spec. A word that must stay in one place
is in ALLOWED with the reason: e.g. a person's name on the "owner" line of a card (shown as "Sorumlu").
"""

import ast
import fnmatch
import re
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml

import sim_ortak

REPO = Path(sim_ortak.__file__).resolve().parents[2]
SIM = REPO / "tez" / "sim"

# pattern -> what to write instead (the decisions of agent-os/specs/2026-12-15-m06-adlandirma-duzeni/spec.md)
FORBIDDEN = {
    r"\bKurt\b": "takip modu (m15) ya da bileşenin adı; kişi adı yalnız kartın owner satırında",
    r"\bOrtatepe": "Pi tespit programı (insan_tespiti) ya da m10; kişi adı yalnız kartın owner satırında",
    r"\bAhmet\b": "kişi adı yalnız kartın owner satırında",
    r"\bHüseyin\b": "kişi adı yalnız kartın owner satırında",
    r"\bClaude\b": "sorumlu kişinin adı (owner: Ahmet Kazal)",
    r"/home/": "~/... ya da depoya göre yol",
    r"Desktop/Follow": "depodaki belge (spec) ya da hiç",
    r"(?i)\bortanca": "medyan",
    r"(?i)\bp95\b": "açık cümle (ölçümlerin %95'i ... altında) ya da dar başlıkta %95 sınırı",
    r"(?i)\bkonu(su|sunu|sundan|suna|sunda|lar|ları|larını|ların)?\b": "topic",
    r"(?i)\bkalp atış": "heartbeat",
    r"(?i)\bkusursuz": "ground truth",
    r"(?i)(?<!-)\btohum": "tekrar numarası (seçenek --tohum görev 3'te --seed olur)",
    r"(?i)\bkapı(sı|sını|sına|sından|ya|yı|dan|lar)?\b": "port",
    r"(?i)\bkısayol": "bağlantı (symlink)",
    r"\bSİM\b": "Sim",
    r"\byol [ABC]\b": "ne olduğunu söyleyen cümle (canlı ULog akışı ...)",
    r"(?i)\btelefon gibi": "işin adı (FOLLOW_TARGET ile konum gönderir)",
    r"(?i)\bRaspberry Pi gibi": "işin adı (AF_LOS gönderir)",
    r"(?i)\bMission Planner": "QGroundControl'deki adı",
    r"\bm/sn\b": "m/s",
    # a duration alone: "sn" (a compound unit keeps "s": m/s, °/s, parça/s; and ms, Hz)
    r"(?:\d|\{\}|\]|–)\s?s(?![\w/²'’-])|(?<![\w/])\[s\]|^ s$|(?<![\w/-])s'(de|dir|den|ten|te|e|ye|lik)\b": "sn",
    r"°/sn\b": "°/s",
    r"\bAdım \d": "spec'teki bölümün adı",
    r"\b(k1|k2|g1|p1|r2|ua|kp)'(s|in|nin|den)\b": "kaynağın adı (ajan takma adı değil)",
    r"(?i)\bgörünen eşiği": "Görünürlük eşiği",
    r"(?i)\bkalkış": "Takeoff",
    r"(?i)\biniş\b|\binişte|\binişe|\binişi": "Land",
    r"(?i)\bbatarya": "Battery",
    r"(?i)\barm'l": "Armed / arm edilince",
    # "sen": the plural imperative, "siz" and its endings
    r"(?i)\b(açın|çalıştırın|yazın|verin|kaydedin|silin|derleyin|başlatın|uygulayın|kapatın|durdurun|değiştirin|bakın"
    r"|yürütün|yapın|üretin|taşıyın|kullanın|koyun|kaldırın|edin|düzenleyin|deneyin|bekleyin|alın|seçin|kurun|okuyun"
    r"|girin|gönderin|ekleyin)\b": "sen (emir kökü: aç, çalıştır, yaz ...)",
    r"(?i)\b\w+m[ae]y[ıi]n\b": "sen (kullanma, çalıştırma ...)",
    r"(?i)\b\w+(siniz|sınız|sunuz|sünüz|leriniz|larınız)\b": "sen",
    r"(?i)(?<![\w-])siz(in|i)?\b": "sen",
}

SECONDS = next(p for p in FORBIDDEN if FORBIDDEN[p] == "sn")

# (file relative to the repository or a glob of files, pattern, a piece of the text it is allowed in): why
ALLOWED = {
    ("tez/sim/bloklar/*.yaml", r"\bAhmet\b", "owner: Ahmet Kazal"): "kartın sorumlusu (arayüzde Sorumlu)",
    ("tez/sim/bloklar/takip_modu.yaml", r"\bKurt\b", "owner: Yusuf Kurt"): "kartın sorumlusu (arayüzde Sorumlu)",
    ("TEZ_README.md", r"\bClaude\b", "Claude Code"): "Agent OS'un çalıştığı aracın adı",
    ("tez/sim/deneme_klasoru.py", SECONDS, "t_sim   [s] sim saati"): "olaylar.txt'nin başlığı (kayıt dosyası, görev 2)",
}

CACHES = {"__pycache__", ".pytest_cache", ".ruff_cache"}


def is_docstring(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> bool:
    parent = parents.get(node)
    if not isinstance(parent, ast.Expr):
        return False
    holder = parents.get(parent)
    return (
        isinstance(holder, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and holder.body[0] is parent
    )


def skip_reason(node: ast.Call) -> ast.AST | None:
    """The reason of pytest.skip("...") or pytest.mark.skipif(..., reason="...")."""
    name = ast.unparse(node.func)
    if name.endswith("skip") and node.args:
        return node.args[0]
    if name.endswith(("skip", "skipif")):
        return next((k.value for k in node.keywords if k.arg == "reason"), None)
    return None


def text_of(node: ast.AST) -> str | None:
    """The text of a string or an f-string, its placeholders as {}."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in node.values)
    return None


def python_texts(path: Path, only_skip_reasons: bool = False) -> Iterator[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    if only_skip_reasons:
        nodes = [skip_reason(n) for n in ast.walk(tree) if isinstance(n, ast.Call)]
    else:
        # an f-string is one text; its parts are not looked at again
        inside = {v for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in n.values}
        nodes = [n for n in ast.walk(tree) if n not in inside and not is_docstring(n, parents)]
    for node in nodes:
        text = text_of(node) if node is not None else None
        # a sentence; or " s", the unit a number is written with (ozet.fmt(x, " s"))
        if text and (re.search(r"\s", text.strip()) or text == " s"):
            yield node.lineno, text


def shell_texts(path: Path) -> Iterator[tuple[int, str]]:
    """The lines of a shell script without its comments (a line of its own, or after the code: " # ...")."""
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        code = line.strip()
        comment = re.search(r"\s#\s", code)
        if comment and code[: comment.start()].count('"') % 2 == 0:
            code = code[: comment.start()].strip()
        if code and not code.startswith("#"):
            yield number, code


def card_texts(path: Path) -> Iterator[tuple[int, str]]:
    """Every string value of a card (keys are names); the line is that of the first line holding the value."""
    lines = path.read_text(encoding="utf-8").splitlines()

    def values(node: object, key: str = "") -> Iterator[tuple[str, str]]:
        if isinstance(node, dict):
            for k, value in node.items():
                yield from values(value, str(k))
        elif isinstance(node, list):
            for value in node:
                yield from values(value, key)
        elif isinstance(node, str):
            yield key, node

    for key, value in values(yaml.safe_load("\n".join(lines))):
        first = value.split()[0] if value.split() else value
        number = next((i for i, line in enumerate(lines, 1) if first in line and not line.lstrip().startswith("#")), 0)
        # with its key ("owner: ..."), so that ALLOWED can name the key
        yield number, f"{key}: {value}"


def cpp_texts(path: Path) -> Iterator[tuple[int, str]]:
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group().count("\n"), path.read_text(encoding="utf-8"), flags=re.S)
    for number, line in enumerate(text.splitlines(), 1):
        code = re.sub(r"//.*", "", line) if '"' not in line.split("//")[0] or line.count('"') % 2 == 0 else line
        for literal in re.findall(r'"((?:[^"\\]|\\.)*)"', code):
            if " " in literal:
                yield number, literal


def document_texts(path: Path) -> Iterator[tuple[int, str]]:
    yield from enumerate(path.read_text(encoding="utf-8").splitlines(), 1)


def files(pattern: str) -> list[Path]:
    return [p for p in sorted(SIM.glob(pattern)) if p.is_file() and not CACHES & set(p.parts)]


def visible_texts() -> Iterator[tuple[str, int, str]]:
    """(file relative to the repository, line, text) of everything a person reads."""
    sources = [
        *((p, python_texts) for p in files("*.py")),
        *((p, lambda p: python_texts(p, only_skip_reasons=True)) for p in files("testler/test_*.py")),
        *((p, shell_texts) for p in [*files("*.sh"), *files("komutlar/*"), *files("testler/*.sh")]),
        *((p, shell_texts) for p in files("airframes/*")),
        *((p, card_texts) for p in files("bloklar/*.yaml")),
        *((p, cpp_texts) for p in [*files("plugins/**/*.hpp"), *files("plugins/**/*.cpp")]),
        *((p, document_texts) for p in [REPO / "TEZ_README.md", *files("models/*/KAYNAK.md")]),
    ]
    for path, reader in sources:
        for number, text in reader(path):
            yield str(path.relative_to(REPO)), number, text


def is_allowed(where: str, pattern: str, text: str) -> bool:
    return any(fnmatch.fnmatch(where, f) and p == pattern and piece in text for f, p, piece in ALLOWED)


def forbidden_in(texts: list[tuple[str, int, str]]) -> list[str]:
    found = []
    for where, number, text in texts:
        for pattern, instead in FORBIDDEN.items():
            if re.search(pattern, text) and not is_allowed(where, pattern, text):
                hit = re.search(pattern, text).group()
                found.append(f"{where}:{number}: '{hit}' -> {instead}   | {' '.join(text.split())[:110]}")
    return found


def test_no_forbidden_word_is_shown_to_a_person():
    found = forbidden_in(list(visible_texts()))
    assert found == [], f"kullanılmayacak sözcük ({len(found)}):\n" + "\n".join(found)


def test_every_allowed_word_is_still_where_it_is_allowed():
    """An exception that is no longer needed is removed from ALLOWED, so that the list stays short and true."""
    texts = list(visible_texts())
    unused = [
        key
        for key in ALLOWED
        if not any(fnmatch.fnmatch(w, key[0]) and re.search(key[1], t) and key[2] in t for w, _, t in texts)
    ]
    assert unused == []


def test_the_m06_spec_has_no_personal_path():
    spec = REPO / "agent-os" / "specs" / "2026-11-16-m06-sim-v2"
    found = [
        f"{path.relative_to(REPO)}:{number}"
        for path in sorted(spec.rglob("*.md"))
        if path.name != "tasks.md"
        for number, line in document_texts(path)
        if "/home/" in line
    ]
    assert found == []


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Kurt'un modu açık değil", 1),
        ("kutu konusundan okunur; Gazebo topic'i", 1),
        ("medyan 24 ms; ölçümlerin %95'i 30 ms'nin altında", 0),
        ("Kalkıştan sonra 8 sn", 1),
        ("Takeoff'tan sonra 8 sn; yarı görünür kare", 0),
        ("komutu çalıştırın", 1),
        ("komutu çalıştır; yalnız sen", 0),
        ("hız 1,4 m/sn", 1),
        ("{} s sonra; [s]; 2 s'de", 1),
        (" s", 1),
        ("1,4 m/s; 60 ms; 30 Hz; 5 parça/s; 50/s; 2 sn'de; t_s; sim saati {} sn", 0),
    ],
)
def test_the_guard_finds_the_words_it_is_meant_to(text, found):
    assert len(forbidden_in([("x", 1, text)])) == found
