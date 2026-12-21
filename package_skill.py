"""Rebuild the installable skill from the explicitly reviewed files only."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
FILES = (
    "SKILL.md", "agents/openai.yaml", "assets/session.html",
    "references/tutoring.md", "references/vault.md",
    "scripts/coach.py", "scripts/notes.py", "scripts/planning.py",
    "scripts/render.py", "scripts/vault.py",
)


def build():
    target = ROOT / "study-coach.zip"
    with ZipFile(target, "w") as archive:
        for name in FILES:
            path = ROOT / "skills" / "study-coach" / name
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"Expected a regular source file at {name}")
            info = ZipInfo("study-coach/" + name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(target) as archive:
        assert archive.testzip() is None
        for name in FILES:
            assert archive.read("study-coach/" + name) == (ROOT / "skills/study-coach" / name).read_bytes()
    return target


if __name__ == "__main__":
    print(build())
