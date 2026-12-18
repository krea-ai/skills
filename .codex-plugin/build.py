#!/usr/bin/env python3
"""Build a self-contained Codex plugin zip for Krea."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from plugin_package import SKIP_DIRS, SKIP_SUFFIXES, ignore_skill_entries, write_zip


PLUGIN_NAME = "krea"
DEFAULT_OUTPUT = Path(".codex-plugin/dist/krea-codex-plugin.zip")
SOURCE_MANIFEST = Path(".codex-plugin/plugin.json")
OVERRIDES_PATH = Path(".codex-plugin/plugin-overrides.json")
MCP_SOURCE = Path(".codex-plugin/.mcp.json")
ASSETS_SOURCE = Path(".codex-plugin/assets")
SKILLS_DEST = Path("skills")
# OpenAI plugin submission limits:
# https://developers.openai.com/plugins/deploy/submission#listing-metadata
LISTING_TEXT_LIMITS = {"displayName": 30, "shortDescription": 30, "longDescription": 4000}
MAX_KEYWORDS = 25
MAX_DESCRIPTION_LENGTH = 1024
# Fields documented for the Codex-format manifest; the upload rejects others,
# such as `interface.screenshots`.
# https://developers.openai.com/plugins/deploy/submission#manifest-fields
ALLOWED_MANIFEST_FIELDS = {
    "id",
    "name",
    "version",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "skills",
    "mcpServers",
    "apps",
    "interface",
    "extensions",
}
ALLOWED_INTERFACE_FIELDS = {
    "displayName",
    "shortDescription",
    "longDescription",
    "developerName",
    "category",
    "capabilities",
    "websiteURL",
    "supportURL",
    "privacyPolicyURL",
    "termsOfServiceURL",
    "defaultPrompt",
    "brandColor",
    "brandColorDark",
    "composerIcon",
    "composerIconDark",
    "logo",
    "logoDark",
}
ALLOWED_OPENAI_EXTENSION_FIELDS = {"onboardingSkill", "review", "publication"}
LISTING_CATEGORIES = {
    "Productivity",
    "Creativity",
    "Developer Tools",
    "Business & Operations",
    "Data & Analytics",
    "Communication",
    "Education & Research",
    "Security",
    "Finance",
    "Healthcare",
    "Travel",
    "Entertainment",
    "Other",
}
MAX_DEFAULT_PROMPTS = 3
MAX_DEFAULT_PROMPT_LENGTH = 128


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Zip path to write. Defaults to {DEFAULT_OUTPUT}.",
    )
    parser.add_argument(
        "--staging-dir",
        type=Path,
        help="Optional directory to keep the assembled plugin root for inspection.",
    )
    parser.add_argument(
        "--include-wip",
        action="store_true",
        help="Package skills currently stored under wip/.",
    )
    parser.add_argument(
        "--no-zip",
        action="store_true",
        help="Assemble and validate the plugin root but do not write a zip.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[1]
    output_path = (repo_root / args.output).resolve() if not args.output.is_absolute() else args.output

    if args.staging_dir is not None:
        staging_root = (
            repo_root / args.staging_dir
            if not args.staging_dir.is_absolute()
            else args.staging_dir
        ).resolve()
        if staging_root.exists():
            shutil.rmtree(staging_root)
        staging_root.mkdir(parents=True)
        cleanup = None
    else:
        cleanup = tempfile.TemporaryDirectory(prefix="krea-codex-plugin-")
        staging_root = Path(cleanup.name)

    try:
        build_plugin_root(
            repo_root=repo_root,
            staging_root=staging_root,
            include_wip=args.include_wip,
        )
        validate_plugin_root(staging_root)

        if not args.no_zip:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            write_zip(staging_root, output_path)
            print(f"Wrote {output_path.relative_to(repo_root)}")
        if args.staging_dir is not None:
            print(f"Staged plugin root at {staging_root}")
    finally:
        if cleanup is not None:
            cleanup.cleanup()

    return 0


def build_plugin_root(*, repo_root: Path, staging_root: Path, include_wip: bool) -> None:
    manifest = load_json(repo_root / SOURCE_MANIFEST)
    overrides = load_json(repo_root / OVERRIDES_PATH)
    manifest = deep_merge(manifest, overrides)
    manifest["name"] = PLUGIN_NAME
    manifest["skills"] = "./skills/"
    manifest["mcpServers"] = "./.mcp.json"
    manifest.pop("apps", None)
    normalize_manifest(manifest)

    write_json(staging_root / ".codex-plugin" / "plugin.json", manifest)
    copy_mcp_config(repo_root, staging_root)
    copy_assets(repo_root, staging_root)
    copy_skills(repo_root, staging_root, include_wip=include_wip)

    for extra in ("README.md", "LICENSE", "VERSION"):
        source = repo_root / extra
        if source.is_file():
            shutil.copy2(source, staging_root / extra)


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return payload


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def normalize_manifest(manifest: dict[str, Any]) -> None:
    interface = manifest.setdefault("interface", {})
    if not isinstance(interface, dict):
        raise ValueError("plugin.json interface must be an object")

    manifest["keywords"] = sorted({str(keyword) for keyword in manifest.get("keywords", [])})


def copy_mcp_config(repo_root: Path, staging_root: Path) -> None:
    source = repo_root / MCP_SOURCE
    if not source.is_file():
        raise FileNotFoundError(f"Missing MCP config: {source}")
    shutil.copy2(source, staging_root / ".mcp.json")


def copy_assets(repo_root: Path, staging_root: Path) -> None:
    source_root = repo_root / ASSETS_SOURCE
    if not source_root.is_dir():
        return
    for source in sorted(source_root.rglob("*")):
        if not source.is_file() or should_skip_asset_file(source, source_root):
            continue
        relative = source.relative_to(source_root)
        # Place assets at the plugin root AND alongside the manifest so
        # interface.logo/composerIcon resolve whether the app treats those
        # paths as plugin-root-relative or manifest-directory-relative.
        for base in (staging_root / "assets", staging_root / ".codex-plugin" / "assets"):
            target = base / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)


def copy_skills(repo_root: Path, staging_root: Path, *, include_wip: bool) -> None:
    skills = discover_skills(repo_root, include_wip=include_wip)
    if not skills:
        raise ValueError("No skill directories found")

    seen: set[str] = set()
    for skill_name, source_root in skills:
        if skill_name in seen:
            raise ValueError(f"Duplicate skill name discovered: {skill_name}")
        seen.add(skill_name)

        target_root = staging_root / SKILLS_DEST / skill_name
        shutil.copytree(
            source_root,
            target_root,
            ignore=ignore_skill_entries,
            copy_function=shutil.copy2,
        )


def discover_skills(repo_root: Path, *, include_wip: bool) -> list[tuple[str, Path]]:
    skills: list[tuple[str, Path]] = []
    for skill_md in sorted(repo_root.rglob("SKILL.md")):
        relative = skill_md.relative_to(repo_root)
        if any(part in SKIP_DIRS for part in relative.parts):
            continue
        if not include_wip and relative.parts[0] == "wip":
            continue
        skill_root = skill_md.parent
        skill_name = read_skill_name(skill_md) or skill_root.name
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", skill_name):
            raise ValueError(f"Invalid skill name `{skill_name}` in {relative}")
        skills.append((skill_name, skill_root))
    return skills


def read_skill_name(skill_md: Path) -> str | None:
    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end == -1:
        return None
    for line in text[4:end].splitlines():
        if line.startswith("name:"):
            return line.split(":", 1)[1].strip().strip("\"'")
    return None


def should_skip_asset_file(path: Path, source_root: Path) -> bool:
    relative = path.relative_to(source_root)
    if path.name.startswith(".") or path.suffix.lower() in SKIP_SUFFIXES:
        return True
    return any(part.startswith(".") or part == "__pycache__" for part in relative.parts)


def validate_plugin_root(staging_root: Path) -> None:
    manifest_path = staging_root / ".codex-plugin" / "plugin.json"
    mcp_path = staging_root / ".mcp.json"
    skills_root = staging_root / "skills"

    manifest = load_json(manifest_path)
    required_manifest_fields = ("name", "version", "description", "author", "skills", "mcpServers", "interface")
    for field in required_manifest_fields:
        if field not in manifest:
            raise ValueError(f"Packaged manifest is missing `{field}`")
    if manifest["name"] != PLUGIN_NAME:
        raise ValueError(f"Packaged manifest name must be `{PLUGIN_NAME}`")
    if manifest["skills"] != "./skills/":
        raise ValueError("Packaged manifest skills path must be `./skills/`")
    if manifest["mcpServers"] != "./.mcp.json":
        raise ValueError("Packaged manifest mcpServers path must be `./.mcp.json`")

    mcp = load_json(mcp_path)
    if not isinstance(mcp.get("mcpServers"), dict):
        raise ValueError(".mcp.json must contain an `mcpServers` object")

    if not skills_root.is_dir():
        raise ValueError("Packaged plugin is missing skills/")
    missing_skill_md = [
        path.name
        for path in sorted(skills_root.iterdir())
        if path.is_dir() and not (path / "SKILL.md").is_file()
    ]
    if missing_skill_md:
        raise ValueError(f"Packaged skills are missing SKILL.md: {', '.join(missing_skill_md)}")

    interface = manifest.get("interface")
    if not isinstance(interface, dict):
        raise ValueError("Packaged manifest interface must be an object")
    for field in ("composerIcon", "logo"):
        assert_packaged_file(staging_root, interface.get(field), f"interface.{field}")
    for field in ("composerIconDark", "logoDark"):
        if field in interface:
            assert_packaged_file(staging_root, interface[field], f"interface.{field}")
    validate_listing(manifest, interface)

    onboarding_skill = manifest.get("extensions", {}).get("com.openai", {}).get("onboardingSkill")
    if onboarding_skill is not None:
        if not str(onboarding_skill).startswith("./skills/"):
            raise ValueError("extensions.com.openai.onboardingSkill must point inside ./skills/")
        assert_packaged_file(staging_root, onboarding_skill, "extensions.com.openai.onboardingSkill")


def validate_listing(manifest: dict[str, Any], interface: dict[str, Any]) -> None:
    errors: list[str] = []
    for label, fields, allowed in (
        ("manifest", manifest, ALLOWED_MANIFEST_FIELDS),
        ("interface", interface, ALLOWED_INTERFACE_FIELDS),
        ('extensions["com.openai"]', manifest.get("extensions", {}).get("com.openai", {}), ALLOWED_OPENAI_EXTENSION_FIELDS),
    ):
        unsupported = sorted(set(fields) - allowed)
        if unsupported:
            errors.append(f"{label} has fields the OpenAI upload rejects: {', '.join(unsupported)}")

    if interface.get("category") not in LISTING_CATEGORIES:
        errors.append(f"interface.category must be one of: {', '.join(sorted(LISTING_CATEGORIES))}")
    if len(str(manifest.get("description", ""))) > MAX_DESCRIPTION_LENGTH:
        errors.append(f"description must be {MAX_DESCRIPTION_LENGTH} characters or fewer")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(manifest.get("version", ""))):
        errors.append("version must be a semantic version such as 1.0.0")
    for field, limit in LISTING_TEXT_LIMITS.items():
        value = interface.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"interface.{field} is required")
        elif len(value) > limit:
            errors.append(f"interface.{field} is {len(value)} characters; the limit is {limit}")

    keywords = manifest.get("keywords", [])
    if len(keywords) > MAX_KEYWORDS:
        errors.append(f"keywords has {len(keywords)} entries; the limit is {MAX_KEYWORDS}")

    prompts = interface.get("defaultPrompt", [])
    prompts = [prompts] if isinstance(prompts, str) else prompts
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

    if errors:
        raise ValueError("Manifest fails OpenAI plugin upload checks:\n  " + "\n  ".join(errors))


def assert_packaged_file(staging_root: Path, raw_path: Any, label: str) -> None:
    if not isinstance(raw_path, str) or not raw_path:
        raise ValueError(f"{label} must be a non-empty asset path")
    path = (staging_root / raw_path).resolve()
    if not path.is_relative_to(staging_root.resolve()) or not path.is_file():
        raise ValueError(f"{label} points to a missing file: {raw_path}")


if __name__ == "__main__":
    raise SystemExit(main())
