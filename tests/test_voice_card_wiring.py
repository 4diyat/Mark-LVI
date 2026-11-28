"""R16: the voice-verification card is wired end to end.

`ui/desktop_voice_card.py` renders the enrollment surface; the shell
exposes the three callbacks the card calls; `main.py` binds the sample
callback to the engine. This test checks the wiring without Qt or audio.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def test_shell_exposes_the_three_voice_callbacks():
    tree = _tree(ROOT / "ui" / "shell.py")
    attrs = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr.startswith("on_voice_auth"):
            attrs.add(node.attr)
    assert {"on_voice_auth_toggle", "on_voice_auth_enroll",
            "on_voice_auth_enroll_samples", "on_voice_auth_delete"} <= attrs


def test_main_binds_the_enroll_samples_callback():
    tree = _tree(ROOT / "main.py")
    bound = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Attribute) and "on_voice_auth" in target.attr:
                    bound.add(target.attr)
    assert "on_voice_auth_enroll_samples" in bound


def test_main_defines_the_enroll_samples_handler():
    tree = _tree(ROOT / "main.py")
    names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    assert "_ui_voice_auth_enroll_samples" in names


def test_security_page_mounts_the_voice_card():
    tree = _tree(ROOT / "ui" / "desktop_security.py")
    src = (ROOT / "ui" / "desktop_security.py").read_text(encoding="utf-8")
    assert "VoiceVerifyCard(" in src
    assert "desktop_voice_card" in src


def test_voice_card_module_is_under_the_ceiling():
    lines = (ROOT / "ui" / "desktop_voice_card.py").read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 600
