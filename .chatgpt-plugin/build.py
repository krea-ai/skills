#!/usr/bin/env python3
"""Build and check the ChatGPT plugin directory ZIP for Krea."""

import json
import struct
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path


SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent
OUTPUT = SOURCE / "dist/krea-chatgpt-plugin.zip"
ASSETS = SOURCE / "assets"
SKILLS = {"krea-generate", "krea-marketing", "krea-motion", "krea-get-started"}

sys.path.insert(0, str(ROOT / "scripts"))
from plugin_package import ignore_skill_entries, write_zip


# These fields come from the live package (app-6a456b312b388191823141ebd1b0f461,
# 3.0.0) and must not change. The dashboard rejects a package that omits the
# plugin's existing MCP server, and the server's origin can't change.
PINNED_FIELDS = {
    "name": "app-6a456b312b388191823141ebd1b0f461",
    "skills": "./skills",
    "mcpServers": "./.mcp.json",
    "author": {"name": "Krea AI, Inc."},
}
PINNED_INTERFACE_FIELDS = {
    "capabilities": ["Interactive", "Read", "Write"],
    "category": "Creativity",
    "displayName": "Krea",
    "developerName": "Krea AI, Inc.",
    "websiteURL": "https://krea.ai/",
    "supportURL": "https://www.krea.ai/docs/user-guide/help-and-support/refunds-and-billing",
    "privacyPolicyURL": "https://www.krea.ai/privacy-policy",
    "termsOfServiceURL": "https://www.krea.ai/terms",
}
MCP_URL = "https://api.krea.ai/openai-mcp"
ALLOWED_FIELDS = {*PINNED_FIELDS, "version", "description", "keywords", "interface", "extensions"}
ALLOWED_INTERFACE_FIELDS = {
    *PINNED_INTERFACE_FIELDS,
    "shortDescription",
    "longDescription",
    "defaultPrompt",
    "composerIcon",
    "logo",
}
ALLOWED_OPENAI_EXTENSION_FIELDS = {"onboardingSkill"}
# https://developers.openai.com/plugins/deploy/submission#listing-metadata
LISTING_TEXT_LIMITS = {"displayName": 30, "shortDescription": 30, "longDescription": 4000}
MAX_DESCRIPTION_LENGTH = 1024
MAX_KEYWORDS = 25
MAX_DEFAULT_PROMPTS = 3
MAX_DEFAULT_PROMPT_LENGTH = 128
MAX_ICON_PIXELS = 1024
MAX_ICON_BYTES = 1024 * 1024


def validate_manifest(manifest: dict) -> list[str]:
    errors: list[str] = []
    interface = manifest.get("interface", {})
    openai = manifest.get("extensions", {}).get("com.openai", {})

    for label, fields, allowed in (
        ("manifest", manifest, ALLOWED_FIELDS),
        ("interface", interface, ALLOWED_INTERFACE_FIELDS),
        ('extensions["com.openai"]', openai, ALLOWED_OPENAI_EXTENSION_FIELDS),
    ):
        if unsupported := sorted(set(fields) - allowed):
            errors.append(f"{label} has fields outside the live package: {', '.join(unsupported)}")
    for label, fields, pinned in (("", manifest, PINNED_FIELDS), ("interface.", interface, PINNED_INTERFACE_FIELDS)):
        for field, expected in pinned.items():
            if fields.get(field) != expected:
                errors.append(f"{label}{field} must stay {json.dumps(expected)} to match the live package")

    if not re.fullmatch(r"\d+\.\d+\.\d+", str(manifest.get("version", ""))):
        errors.append("version must be a semantic version such as 3.0.2")
    description = manifest.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append("description is required")
    elif len(description) > MAX_DESCRIPTION_LENGTH:
        errors.append(f"description is {len(description)} characters; the limit is {MAX_DESCRIPTION_LENGTH}")
    for field, limit in LISTING_TEXT_LIMITS.items():
        value = interface.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"interface.{field} is required")
        elif len(value) > limit:
            errors.append(f"interface.{field} is {len(value)} characters; the limit is {limit}")

    keywords = manifest.get("keywords", [])
    if len(keywords) > MAX_KEYWORDS:
        errors.append(f"keywords has {len(keywords)} entries; the limit is {MAX_KEYWORDS}")
    if len(set(keywords)) != len(keywords):
        errors.append("keywords must be unique")

    prompts = interface.get("defaultPrompt", [])
    if len(prompts) > MAX_DEFAULT_PROMPTS:
        errors.append(f"interface.defaultPrompt has {len(prompts)} prompts; the limit is {MAX_DEFAULT_PROMPTS}")
    if len(set(prompts)) != len(prompts):
        errors.append("interface.defaultPrompt entries must be unique")
    for index, prompt in enumerate(prompts):
        if len(prompt) > MAX_DEFAULT_PROMPT_LENGTH:
            errors.append(
                f"interface.defaultPrompt[{index}] is {len(prompt)} characters; the limit is {MAX_DEFAULT_PROMPT_LENGTH}"
            )
        if "@" in prompt:
            errors.append(f"interface.defaultPrompt[{index}] must not contain @mentions")
    return errors


def validate_zip(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        manifest = json.loads(archive.read(".codex-plugin/plugin.json"))
        errors = validate_manifest(manifest)
        servers = json.loads(archive.read(".mcp.json")).get("mcpServers", {})
        if [server.get("url") for server in servers.values()] != [MCP_URL]:
            errors.append(f".mcp.json must declare exactly one server at {MCP_URL}")

        onboarding_skill = manifest.get("extensions", {}).get("com.openai", {}).get("onboardingSkill")
        if onboarding_skill is not None and onboarding_skill.removeprefix("./") not in names:
            errors.append(f"onboardingSkill points to a file that is not packaged: {onboarding_skill}")
        for field in ("composerIcon", "logo"):
            icon = manifest.get("interface", {}).get(field)
            if not isinstance(icon, str) or icon.removeprefix("./") not in names:
                errors.append(f"interface.{field} must point to a packaged image")
                continue
            data = archive.read(icon.removeprefix("./"))
            width, height = struct.unpack(">II", data[16:24])
            if not data.startswith(b"\x89PNG") or max(width, height) > MAX_ICON_PIXELS or len(data) > MAX_ICON_BYTES:
                errors.append(f"interface.{field} must be a PNG of at most {MAX_ICON_PIXELS}x{MAX_ICON_PIXELS} pixels and 1 MiB")
        if missing := {f"skills/{name}/SKILL.md" for name in SKILLS} - names:
            errors.append(f"Missing skills: {sorted(missing)}")
        for name in sorted(names):
            parts = Path(name).parts
            if name not in {".codex-plugin/plugin.json", ".mcp.json"} and parts[0] not in {"skills", "assets"}:
                errors.append(f"Unexpected file outside skills/: {name}")
            elif parts[0] == "skills" and parts[1] not in SKILLS:
                errors.append(f"Unexpected skill path: {name}")
    if errors:
        raise ValueError("ChatGPT plugin package fails checks:\n  " + "\n  ".join(errors))


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as tmp:
        stage = Path(tmp) / "plugin"
        (stage / ".codex-plugin").mkdir(parents=True)
        shutil.copy2(SOURCE / "plugin.json", stage / ".codex-plugin/plugin.json")
        shutil.copy2(SOURCE / ".mcp.json", stage / ".mcp.json")
        shutil.copytree(ASSETS, stage / "assets")
        for name in SKILLS:
            shutil.copytree(ROOT / name, stage / "skills" / name, ignore=ignore_skill_entries)

        archive = Path(tmp) / OUTPUT.name
        write_zip(stage, archive)
        validate_zip(archive)
        archive.replace(OUTPUT)
    print(f"Wrote {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
