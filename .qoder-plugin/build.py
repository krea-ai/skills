#!/usr/bin/env python3
"""Build and check the Krea plugin ZIP for Qoder."""

import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path


SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent
OUTPUT = SOURCE / "dist/krea-qoder-plugin.zip"
SKILLS = {"krea-generate", "krea-marketing", "krea-motion"}

sys.path.insert(0, str(ROOT / "scripts"))
from plugin_package import ignore_skill_entries, write_zip


def validate_zip(path: Path) -> None:
    if path.stat().st_size > 20_000_000:
        raise ValueError("Qoder plugin exceeds 20 MB")
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read(".qoder-plugin/plugin.json"))
        if manifest["name"] != "krea" or manifest["version"] != (ROOT / "VERSION").read_text().strip():
            raise ValueError("Expected the krea manifest at the repository version")
        if manifest["skills"] != "./skills/" or manifest["mcpServers"] != "./.mcp.json":
            raise ValueError("Invalid Qoder component paths")
        mcp = json.loads(archive.read(".mcp.json"))
        if mcp != {"mcpServers": {"krea": {"url": "https://api.krea.ai/mcp"}}}:
            raise ValueError("Expected only the unrestricted Krea MCP server")

        names = set(archive.namelist())
        required = {"README.md", "LICENSE"} | {f"skills/{name}/SKILL.md" for name in SKILLS}
        if missing := required - names:
            raise ValueError(f"Missing Qoder files: {sorted(missing)}")
        for name in names:
            parts = Path(name).parts
            if any(part in {".claude-plugin", ".codex-plugin"} or part.startswith(".env") for part in parts):
                raise ValueError(f"Forbidden Qoder file: {name}")
            if parts[0] == "skills" and parts[1] not in SKILLS:
                raise ValueError(f"Unexpected skill path: {name}")


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as tmp:
        stage = Path(tmp) / "plugin"
        (stage / ".qoder-plugin").mkdir(parents=True)
        shutil.copy2(SOURCE / "plugin.json", stage / ".qoder-plugin/plugin.json")
        for name in (".mcp.json", "README.md"):
            shutil.copy2(SOURCE / name, stage / name)
        shutil.copy2(ROOT / "LICENSE", stage / "LICENSE")
        for name in SKILLS:
            shutil.copytree(ROOT / name, stage / "skills" / name, ignore=ignore_skill_entries)

        archive = Path(tmp) / OUTPUT.name
        write_zip(stage, archive)
        validate_zip(archive)
        archive.replace(OUTPUT)
    print(f"Wrote {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
