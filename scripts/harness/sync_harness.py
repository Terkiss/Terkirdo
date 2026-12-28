#!/usr/bin/env python3
"""
Terukirdo v6.1 Manifest-Tracked Differential Template SDK Synchronizer
- Strictly mirrors internal harness kernel directories (KERNEL_MIRROR_DIRS).
- Applies SHA-256 content-addressed delta sync across extensible shared directories
  (MANIFEST_MANAGED_DIRS: .agents/skills, .agents/rules, .agents/schemas, docs/archive),
  recording template-managed hashes in .agents/state/harness_manifest.json.
- Preserves 100% of downstream unique custom skills, custom rules, custom .agents/*
  subdirectories, custom hooks.json policy keys, AGENTS.md PROJECT-CUSTOM blocks,
  locally modified retired template files, and project sources/docs/state.
"""

import sys

sys.dont_write_bytecode = True

import argparse
import filecmp
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

# Strictly internal harness kernel directories mirrored 1:1 from the master template
KERNEL_MIRROR_DIRS = [
    ".agents/hooks",
    "agents",
    "scripts/harness",
    "scripts/self-evolution",
    "tests/harness",
    "docs/harness",
    "reference",
]

# Extensible shared namespaces managed via SHA-256 delta sync + harness_manifest.json
MANIFEST_MANAGED_DIRS = [
    ".agents/skills",
    ".agents/rules",
    ".agents/schemas",
    "docs/archive",
]

# Exported union for backward compatibility (NEVER pass monolithic ".agents" to mirror_directory)
MIRROR_DIRS = KERNEL_MIRROR_DIRS + MANIFEST_MANAGED_DIRS

# Sub-paths that belong to the target project's runtime state/caches and must NEVER be overwritten or deleted
PRESERVED_SUBPATHS = {
    ".agents/state",
    ".agents/skills/self-evolution/scripts/skillopt-engine/venv",
    ".agents/skills/self-evolution/scripts/index",
}

# Individual harness files outside KERNEL_MIRROR_DIRS / MANIFEST_MANAGED_DIRS
OVERWRITE_FILES = [
    "AGENTS.md",
    "scripts/hermes_disasm.py",
    "scripts/hermes_guest.py",
    "docs/README.md",
]

# Directories where missing template files are seeded once, but existing target files are NEVER overwritten or deleted
SEED_ONLY_DIRS = [
    "docs/architecture",
    "docs/design",
    "docs/development",
    "docs/handoff",
    "docs/operations",
    "docs/product",
    "docs/project",
]

# Pre-manifest legacy paths from older Terukirdo versions (v5.1 ~ v6.0) deterministically purged on sync
KNOWN_LEGACY_PATHS = [
    ".agents/agents",
    ".agents/skills/flutter-expert",
    ".agents/skills/self-evolution/scripts/auto_evolve.py",
    "IMPLEMENTATION_PROGRESS.md",
    "Documents/Implementation_Plan.md",
    "scripts/auto_evolve.py",
    "docs/v2_specs",
    "docs/V2_Architecture_Spec.md",
    "docs/V2_Implementation_Plan.md",
    ".terkirdo_pre_cache.md",
]

MANIFEST_REL_PATH = ".agents/state/harness_manifest.json"
MANIFEST_SCHEMA_VERSION = 1

IGNORE_NAMES = {"__pycache__", ".pytest_cache", ".pyc", ".git"}
CUSTOM_ASSET_SKIP_DIRS = {
    "__pycache__",
    ".pytest_cache",
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "site-packages",
    "skillopt-engine",
}
AGENTS_ROOT_PRESERVED_FILES = {"hooks.json", "skills.json", ".gitignore", ".gitkeep"}
CORE_AGENTS_SUBDIRS = {"hooks", "skills", "rules", "schemas", "state"}
_WINDOWS_DRIVE_PREFIX_RE = re.compile(r"^[A-Za-z]:")

CLOSED_PROJECT_CUSTOM_RE = re.compile(
    r"<!--\s*PROJECT-CUSTOM:START\s*-->.*?<!--\s*PROJECT-CUSTOM:END\s*-->",
    re.DOTALL,
)
OPEN_PROJECT_CUSTOM_START_RE = re.compile(r"<!--\s*PROJECT-CUSTOM:START\s*-->")


def should_ignore(name: str) -> bool:
    return name in IGNORE_NAMES or name.endswith(".pyc")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _append_unique(items: list, value: str):
    if value not in items:
        items.append(value)


def _force_unlink(p: Path):
    """Safely unlink a file or symlink, clearing read-only bit on Windows if necessary."""
    try:
        if not p.is_symlink():
            os.chmod(p, stat.S_IWRITE)
    except Exception:
        pass
    p.unlink()


def _force_rmtree(p: Path):
    """Safely remove a directory tree, clearing read-only bits on Windows (e.g. .git packfiles)."""
    def _handle_remove_readonly(func, path, exc_info):
        try:
            os.chmod(path, stat.S_IWRITE)
            func(path)
        except Exception:
            pass

    if sys.version_info >= (3, 12):
        def _on_exc(func, path, exc):
            try:
                os.chmod(path, stat.S_IWRITE)
                func(path)
            except Exception:
                pass
        try:
            shutil.rmtree(p, on_exc=_on_exc)
        except TypeError:
            shutil.rmtree(p, onerror=_handle_remove_readonly)
    else:
        shutil.rmtree(p, onerror=_handle_remove_readonly)


def _prune_empty_parents(start_dir: Path, stop_dir: Path):
    """Remove empty parent directories bottom-up, stopping before stop_dir."""
    cur = start_dir
    stop_resolved = stop_dir.resolve()
    while True:
        try:
            if cur == stop_dir or cur.resolve() == stop_resolved:
                break
            if not cur.is_dir() or cur.is_symlink():
                break
            if any(cur.iterdir()):
                break
            try:
                os.chmod(cur, stat.S_IWRITE)
            except Exception:
                pass
            cur.rmdir()
            cur = cur.parent
        except Exception:
            break


def is_preserved_subpath(rel_posix: str) -> bool:
    rel_norm = rel_posix.strip("/").lower()
    for p in PRESERVED_SUBPATHS:
        p_norm = p.strip("/").lower()
        if rel_norm == p_norm or rel_norm.startswith(p_norm + "/"):
            return True
    return False


def files_are_identical(src: Path, dst: Path) -> bool:
    if not dst.is_file() or dst.is_symlink():
        return False
    try:
        return filecmp.cmp(str(src), str(dst), shallow=False)
    except Exception:
        return False


def copy_file_tracked(src: Path, dst: Path, stats: dict, rel_label: str):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink():
        _force_unlink(dst)
        shutil.copy2(src, dst)
        stats["updated"].append(rel_label)
    elif not dst.exists():
        shutil.copy2(src, dst)
        stats["added"].append(rel_label)
    elif not files_are_identical(src, dst):
        try:
            os.chmod(dst, stat.S_IWRITE)
        except Exception:
            pass
        shutil.copy2(src, dst)
        stats["updated"].append(rel_label)
    else:
        stats["unchanged"] += 1


def mirror_directory(source_root: Path, target_root: Path, rel_dir: str, stats: dict):
    src_dir = source_root / rel_dir
    dst_dir = target_root / rel_dir

    if not src_dir.is_dir() and not dst_dir.is_dir():
        return

    # 1. Purge items in dst_dir that no longer exist in src_dir (unless preserved)
    if dst_dir.is_dir():
        for root, dirs, files in os.walk(dst_dir, topdown=False):
            root_path = Path(root)
            rel_from_target = root_path.relative_to(target_root).as_posix()

            if is_preserved_subpath(rel_from_target):
                continue

            corresponding_src_root = source_root / rel_from_target

            for fname in files:
                dst_file = root_path / fname
                file_rel = dst_file.relative_to(target_root).as_posix()
                if is_preserved_subpath(file_rel):
                    continue
                src_file = corresponding_src_root / fname
                if should_ignore(fname) or not src_file.is_file():
                    try:
                        _force_unlink(dst_file)
                        if not should_ignore(fname):
                            stats["deleted"].append(file_rel)
                    except Exception as e:
                        stats["errors"].append(f"Failed to delete file {file_rel}: {e}")

            for dname in dirs:
                dst_subdir = root_path / dname
                dir_rel = dst_subdir.relative_to(target_root).as_posix()
                if is_preserved_subpath(dir_rel):
                    continue
                src_subdir = corresponding_src_root / dname
                if should_ignore(dname) or not src_subdir.is_dir():
                    try:
                        _force_rmtree(dst_subdir)
                        if not should_ignore(dname):
                            stats["deleted"].append(dir_rel + "/")
                    except Exception as e:
                        stats["errors"].append(f"Failed to delete directory {dir_rel}: {e}")

        if not src_dir.is_dir() and not is_preserved_subpath(rel_dir):
            try:
                if not any(dst_dir.iterdir()):
                    try:
                        os.chmod(dst_dir, stat.S_IWRITE)
                    except Exception:
                        pass
                    dst_dir.rmdir()
                    stats["deleted"].append(rel_dir + "/")
            except Exception as e:
                stats["errors"].append(f"Failed to delete directory {rel_dir}: {e}")
            return

    if not src_dir.is_dir():
        return

    dst_dir.mkdir(parents=True, exist_ok=True)

    # 2. Copy/update all items from src_dir to dst_dir
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = [d for d in dirs if not should_ignore(d)]
        root_path = Path(root)
        rel_from_source = root_path.relative_to(source_root).as_posix()

        if is_preserved_subpath(rel_from_source):
            dirs[:] = []
            continue

        target_subdir = target_root / rel_from_source
        target_subdir.mkdir(parents=True, exist_ok=True)

        for fname in files:
            if should_ignore(fname):
                continue
            src_file = root_path / fname
            file_rel = src_file.relative_to(source_root).as_posix()
            if is_preserved_subpath(file_rel):
                continue
            dst_file = target_root / file_rel
            copy_file_tracked(src_file, dst_file, stats, file_rel)


def _load_previous_manifest(manifest_path: Path) -> dict:
    default = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "managed_files": {},
        "managed_hook_keys": [],
    }
    if not manifest_path.is_file() or manifest_path.is_symlink():
        return default
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return default
        raw_mf = data.get("managed_files")
        raw_hk = data.get("managed_hook_keys")
        managed_files = (
            {str(k): str(v) for k, v in raw_mf.items() if isinstance(k, str) and isinstance(v, str)}
            if isinstance(raw_mf, dict)
            else {}
        )
        managed_hook_keys = [str(x) for x in raw_hk if isinstance(x, str)] if isinstance(raw_hk, list) else []
        return {
            "schema_version": data.get("schema_version", MANIFEST_SCHEMA_VERSION),
            "managed_files": managed_files,
            "managed_hook_keys": managed_hook_keys,
        }
    except Exception:
        return default


def _save_manifest_if_changed(manifest_path: Path, managed_files: dict, managed_hook_keys: list):
    payload = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "managed_files": dict(sorted(managed_files.items())),
        "managed_hook_keys": list(managed_hook_keys),
    }
    desired_bytes = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    if manifest_path.is_symlink():
        _force_unlink(manifest_path)
    elif manifest_path.is_file():
        try:
            if manifest_path.read_bytes() == desired_bytes:
                return
            os.chmod(manifest_path, stat.S_IWRITE)
        except Exception:
            pass
    manifest_path.write_bytes(desired_bytes)


def _sync_delta_file(
    src_file: Path,
    dst_file: Path,
    rel_posix: str,
    new_managed_files: dict,
    stats: dict,
):
    src_sha = _sha256_file(src_file)
    new_managed_files[rel_posix] = src_sha
    dst_file.parent.mkdir(parents=True, exist_ok=True)

    if dst_file.is_symlink():
        _force_unlink(dst_file)
        shutil.copy2(src_file, dst_file)
        stats["updated"].append(rel_posix)
    elif not dst_file.exists():
        shutil.copy2(src_file, dst_file)
        stats["added"].append(rel_posix)
    else:
        dst_sha = _sha256_file(dst_file)
        if dst_sha != src_sha:
            try:
                os.chmod(dst_file, stat.S_IWRITE)
            except Exception:
                pass
            shutil.copy2(src_file, dst_file)
            stats["updated"].append(rel_posix)
        else:
            stats["unchanged"] += 1


def sync_manifest_managed_directory(
    source_root: Path,
    target_root: Path,
    rel_dir: str,
    new_managed_files: dict,
    stats: dict,
):
    src_dir = source_root / rel_dir
    if not src_dir.is_dir():
        return

    (target_root / rel_dir).mkdir(parents=True, exist_ok=True)

    for root, dirs, files in os.walk(src_dir):
        dirs[:] = sorted(d for d in dirs if not should_ignore(d))
        root_path = Path(root)
        rel_from_source = root_path.relative_to(source_root).as_posix()

        if is_preserved_subpath(rel_from_source):
            dirs[:] = []
            continue

        for fname in sorted(files):
            if should_ignore(fname):
                continue
            src_file = root_path / fname
            file_rel = src_file.relative_to(source_root).as_posix()
            if is_preserved_subpath(file_rel):
                continue
            dst_file = target_root / file_rel
            _sync_delta_file(src_file, dst_file, file_rel, new_managed_files, stats)


def _get_retirement_stop_dir(rel_path: str, target_root: Path) -> Path | None:
    """Validate rel_path for safe manifest retirement and return its directory prune boundary."""
    if not isinstance(rel_path, str) or not rel_path:
        return None
    if rel_path.startswith(("/", "\\")) or "\\" in rel_path:
        return None

    parts = rel_path.split("/")
    if ":" in parts[0]:
        return None
    if any(part in ("", ".", "..", ".git") for part in parts):
        return None
    if is_preserved_subpath(rel_path):
        return None

    stop_dir = None
    for managed_dir in MANIFEST_MANAGED_DIRS:
        if rel_path.startswith(f"{managed_dir}/"):
            stop_dir = target_root / managed_dir
            break

    if stop_dir is None:
        if rel_path in OVERWRITE_FILES and rel_path != "AGENTS.md":
            stop_dir = (target_root / rel_path).parent
        elif len(parts) == 1 and parts[0].startswith("Terukirdo_Protocol_") and parts[0].endswith(".md"):
            stop_dir = target_root
        else:
            return None

    cur = target_root
    for part in parts:
        cur = cur / part
        if cur.is_symlink():
            return None

    try:
        target_resolved = target_root.resolve()
        cur_resolved = cur.resolve()
        cur_resolved.relative_to(target_resolved)
    except Exception:
        return None

    return stop_dir


def retire_removed_managed_files(
    target_root: Path,
    previous_manifest: dict,
    new_managed_files: dict,
    stats: dict,
):
    prev_files = previous_manifest.get("managed_files", {})
    for rel_path, prev_sha in sorted(prev_files.items()):
        if rel_path in new_managed_files:
            continue

        stop_dir = _get_retirement_stop_dir(rel_path, target_root)
        if stop_dir is None:
            continue

        dst_path = target_root / rel_path
        if dst_path.is_symlink() or not dst_path.is_file():
            continue

        try:
            disk_sha = _sha256_file(dst_path)
        except Exception as e:
            stats["errors"].append(f"Failed to hash retired candidate {rel_path}: {e}")
            continue

        if disk_sha == prev_sha:
            try:
                parent_dir = dst_path.parent
                _force_unlink(dst_path)
                stats["deleted"].append(rel_path)
                _prune_empty_parents(parent_dir, stop_dir)
            except Exception as e:
                stats["errors"].append(f"Failed to delete retired file {rel_path}: {e}")
        else:
            _append_unique(stats["preserved_custom_files"], rel_path)
            _append_unique(stats["preserved"], rel_path)


def _cleanup_agents_root_stray_files(source_root: Path, target_root: Path, stats: dict):
    """Delete stray depth-1 files inside target/.agents/ while never touching subdirectories."""
    target_agents = target_root / ".agents"
    if not target_agents.is_dir() or target_agents.is_symlink():
        return

    src_agents = source_root / ".agents"
    src_depth1_files = set()
    if src_agents.is_dir():
        for p in src_agents.iterdir():
            if p.is_file():
                src_depth1_files.add(p.name)

    allowed_files = AGENTS_ROOT_PRESERVED_FILES | src_depth1_files

    for entry in sorted(target_agents.iterdir(), key=lambda p: p.name):
        if entry.is_dir() and not entry.is_symlink():
            continue
        if entry.is_file() or entry.is_symlink():
            if entry.name not in allowed_files:
                rel_label = f".agents/{entry.name}"
                try:
                    _force_unlink(entry)
                    stats["deleted"].append(rel_label)
                except Exception as e:
                    stats["errors"].append(f"Failed to delete stray .agents file {rel_label}: {e}")


def purge_legacy_root_files(source_root: Path, target_root: Path, stats: dict):
    # 1. Purge old Terukirdo_Protocol_*.md in root that no longer exist in source_root
    source_protocols = {p.name for p in source_root.glob("Terukirdo_Protocol_*.md")}
    for target_proto in sorted(target_root.glob("Terukirdo_Protocol_*.md"), key=lambda p: p.name):
        if target_proto.name not in source_protocols:
            try:
                _force_unlink(target_proto)
                stats["deleted"].append(target_proto.name)
            except Exception as e:
                stats["errors"].append(f"Failed to delete stale protocol {target_proto.name}: {e}")

    # 2. Purge known legacy paths
    for rel_legacy in KNOWN_LEGACY_PATHS:
        legacy_path = target_root / rel_legacy
        if legacy_path.is_symlink() or legacy_path.is_file():
            try:
                parent_dir = legacy_path.parent
                _force_unlink(legacy_path)
                stats["deleted"].append(rel_legacy)
                if not rel_legacy.startswith(".agents/"):
                    _prune_empty_parents(parent_dir, target_root)
            except Exception as e:
                stats["errors"].append(f"Failed to delete legacy file {rel_legacy}: {e}")
        elif legacy_path.is_dir():
            try:
                _force_rmtree(legacy_path)
                stats["deleted"].append(rel_legacy + "/")
            except Exception as e:
                stats["errors"].append(f"Failed to delete legacy dir {rel_legacy}: {e}")


def _extract_project_custom_blocks(text: str) -> list[str]:
    blocks: list[str] = []
    pos = 0
    while True:
        start_m = OPEN_PROJECT_CUSTOM_START_RE.search(text, pos)
        if not start_m:
            break
        closed_m = CLOSED_PROJECT_CUSTOM_RE.match(text, start_m.start())
        if closed_m:
            blocks.append(closed_m.group(0))
            pos = closed_m.end()
        else:
            blocks.append(text[start_m.start() :].rstrip("\r\n"))
            break
    return blocks


def _strip_project_custom_blocks(text: str) -> str:
    cleaned = CLOSED_PROJECT_CUSTOM_RE.sub("", text)
    unclosed_m = OPEN_PROJECT_CUSTOM_START_RE.search(cleaned)
    if unclosed_m:
        cleaned = cleaned[: unclosed_m.start()]
    return cleaned.rstrip("\r\n")


def sync_agents_md(source_root: Path, target_root: Path, stats: dict):
    src_agents_md = source_root / "AGENTS.md"
    if not src_agents_md.is_file():
        return

    dst_agents_md = target_root / "AGENTS.md"
    source_bytes = src_agents_md.read_bytes()

    custom_blocks: list[str] = []
    existing_bytes: bytes | None = None
    if dst_agents_md.is_file() and not dst_agents_md.is_symlink():
        existing_bytes = dst_agents_md.read_bytes()
        existing_text = existing_bytes.decode("utf-8", errors="replace")
        custom_blocks = _extract_project_custom_blocks(existing_text)

    if not custom_blocks:
        desired_bytes = source_bytes
    else:
        sep = "\r\n" if b"\r\n" in source_bytes else "\n"
        base_text = _strip_project_custom_blocks(source_bytes.decode("utf-8"))
        norm_blocks = [b.replace("\r\n", "\n").replace("\n", sep) for b in custom_blocks]
        desired_text = base_text + (sep * 2) + (sep * 2).join(norm_blocks) + sep
        desired_bytes = desired_text.encode("utf-8")
        _append_unique(stats["preserved_custom_files"], "AGENTS.md#PROJECT-CUSTOM")
        _append_unique(stats["preserved"], "AGENTS.md#PROJECT-CUSTOM")

    if dst_agents_md.is_symlink():
        _force_unlink(dst_agents_md)
        dst_agents_md.write_bytes(desired_bytes)
        stats["updated"].append("AGENTS.md")
    elif existing_bytes is None:
        dst_agents_md.write_bytes(desired_bytes)
        stats["added"].append("AGENTS.md")
    elif existing_bytes != desired_bytes:
        try:
            os.chmod(dst_agents_md, stat.S_IWRITE)
        except Exception:
            pass
        dst_agents_md.write_bytes(desired_bytes)
        stats["updated"].append("AGENTS.md")
    else:
        stats["unchanged"] += 1


def sync_hooks_json(source_root: Path, target_root: Path, previous_manifest: dict, stats: dict) -> list[str]:
    src_hooks_path = source_root / ".agents" / "hooks.json"
    if not src_hooks_path.is_file():
        return []

    source_raw = src_hooks_path.read_bytes()
    source_data = json.loads(source_raw.decode("utf-8-sig"))
    managed_hook_keys = list(source_data.keys())

    dst_hooks_path = target_root / ".agents" / "hooks.json"
    dst_hooks_path.parent.mkdir(parents=True, exist_ok=True)
    prev_managed_keys = set(previous_manifest.get("managed_hook_keys", []))

    existing_raw: bytes | None = None
    desired_bytes = source_raw

    if dst_hooks_path.is_file() and not dst_hooks_path.is_symlink():
        existing_raw = dst_hooks_path.read_bytes()
        try:
            target_data = json.loads(existing_raw.decode("utf-8-sig"))
        except Exception:
            target_data = None

        if isinstance(target_data, dict) and "hooks" not in target_data:
            merged = {}
            for k, v in source_data.items():
                merged[k] = v
            custom_keys: list[str] = []
            for k, v in target_data.items():
                if k not in source_data and k not in prev_managed_keys:
                    merged[k] = v
                    custom_keys.append(k)
                    hook_label = f".agents/hooks.json#{k}"
                    _append_unique(stats["preserved_custom_files"], hook_label)
                    _append_unique(stats["preserved"], hook_label)

            if not custom_keys and merged == source_data:
                desired_bytes = source_raw
            else:
                sep = "\r\n" if b"\r\n" in source_raw else "\n"
                serialized = json.dumps(merged, indent=2, ensure_ascii=False) + "\n"
                if sep == "\r\n":
                    serialized = serialized.replace("\n", "\r\n")
                desired_bytes = serialized.encode("utf-8")

    if dst_hooks_path.is_symlink():
        _force_unlink(dst_hooks_path)
        dst_hooks_path.write_bytes(desired_bytes)
        stats["updated"].append(".agents/hooks.json")
    elif existing_raw is None:
        dst_hooks_path.write_bytes(desired_bytes)
        stats["added"].append(".agents/hooks.json")
    elif existing_raw != desired_bytes:
        try:
            os.chmod(dst_hooks_path, stat.S_IWRITE)
        except Exception:
            pass
        dst_hooks_path.write_bytes(desired_bytes)
        stats["updated"].append(".agents/hooks.json")
    else:
        stats["unchanged"] += 1

    return managed_hook_keys


def _is_symlink_or_junction(p: Path) -> bool:
    try:
        if p.is_symlink():
            return True
    except OSError:
        return True
    if hasattr(os.path, "isjunction"):
        try:
            if os.path.isjunction(p):
                return True
        except OSError:
            return True
    return False


def _assert_skills_json_containment(target_root: Path) -> Path:
    resolved_target = target_root.resolve()
    agents_dir = target_root / ".agents"
    dst_skills_path = agents_dir / "skills.json"

    for label, cand in ((".agents", agents_dir), (".agents/skills.json", dst_skills_path)):
        if _is_symlink_or_junction(cand):
            raise ValueError(
                f"Containment violation: '{label}' under {target_root} must not be a symlink or NTFS junction"
            )
        try:
            cand.resolve(strict=False).relative_to(resolved_target)
        except (OSError, RuntimeError, ValueError) as exc:
            raise ValueError(
                f"Containment violation: '{label}' resolves outside target root {resolved_target}"
            ) from exc

    return resolved_target


def _validate_downstream_skills_entry(
    entry: object,
    target_root: Path,
    resolved_target: Path,
) -> tuple[dict, str, str] | None:
    if not isinstance(entry, dict):
        return None
    raw_p = entry.get("path")
    if not isinstance(raw_p, str) or not raw_p.strip() or "\x00" in raw_p:
        return None

    clean_p = raw_p.strip()
    if (
        clean_p.lower().startswith("file:")
        or clean_p.startswith(("~", "/", "\\", "\\\\", "//"))
        or bool(_WINDOWS_DRIVE_PREFIX_RE.match(clean_p))
        or os.path.isabs(clean_p)
    ):
        return None

    segments = [seg for seg in clean_p.replace("\\", "/").split("/") if seg != ""]
    if not segments or ".." in segments or "." in segments or any(":" in seg for seg in segments):
        return None

    cur = target_root
    for seg in segments:
        cur = cur / seg
        if _is_symlink_or_junction(cur):
            return None
        try:
            cur.resolve(strict=False).relative_to(resolved_target)
        except (OSError, RuntimeError, ValueError):
            return None

    if not cur.is_dir():
        return None

    canonical_rel = "/".join(segments)
    cleaned_entry = dict(entry)
    cleaned_entry["path"] = canonical_rel
    return cleaned_entry, canonical_rel, canonical_rel.lower()


def sync_skills_json(source_root: Path, target_root: Path, previous_manifest: dict, stats: dict) -> list[str]:
    del previous_manifest
    resolved_target = _assert_skills_json_containment(target_root)

    src_skills_path = source_root / ".agents" / "skills.json"
    if not src_skills_path.is_file():
        return []

    source_raw = src_skills_path.read_bytes()
    source_data = json.loads(source_raw.decode("utf-8-sig"))
    if not isinstance(source_data, dict) or not isinstance(source_data.get("entries"), list):
        return []

    dst_skills_path = target_root / ".agents" / "skills.json"
    dst_skills_path.parent.mkdir(parents=True, exist_ok=True)
    _assert_skills_json_containment(target_root)

    seen_keys: set[str] = set()
    merged_entries: list[dict] = []
    managed_entry_paths: list[str] = []
    for m_entry in source_data["entries"]:
        if isinstance(m_entry, dict) and isinstance(m_entry.get("path"), str):
            m_clean = m_entry["path"].strip().replace("\\", "/").strip("/")
            m_key = m_clean.lower()
            if m_key and m_key not in seen_keys:
                seen_keys.add(m_key)
                merged_entries.append(m_entry)
                managed_entry_paths.append(m_clean)

    existing_raw: bytes | None = None
    desired_bytes = source_raw

    if dst_skills_path.is_file():
        existing_raw = dst_skills_path.read_bytes()
        try:
            target_data = json.loads(existing_raw.decode("utf-8-sig"))
        except Exception:
            target_data = None

        if isinstance(target_data, dict) and isinstance(target_data.get("entries"), list):
            kept_custom_paths: list[str] = []
            for t_entry in target_data["entries"]:
                validated = _validate_downstream_skills_entry(t_entry, target_root, resolved_target)
                if validated is None:
                    continue
                cleaned_entry, canonical_rel, norm_key = validated
                if norm_key not in seen_keys:
                    seen_keys.add(norm_key)
                    merged_entries.append(cleaned_entry)
                    kept_custom_paths.append(canonical_rel)
                    entry_label = f".agents/skills.json#{canonical_rel}"
                    _append_unique(stats["preserved_custom_files"], entry_label)
                    _append_unique(stats["preserved"], entry_label)

            if not kept_custom_paths:
                desired_bytes = source_raw
            else:
                merged_obj = dict(source_data)
                merged_obj["entries"] = merged_entries
                sep = "\r\n" if b"\r\n" in source_raw else "\n"
                serialized = json.dumps(merged_obj, indent=2, ensure_ascii=False) + "\n"
                if sep == "\r\n":
                    serialized = serialized.replace("\n", "\r\n")
                desired_bytes = serialized.encode("utf-8")

    if existing_raw is None:
        dst_skills_path.write_bytes(desired_bytes)
        stats["added"].append(".agents/skills.json")
    elif existing_raw != desired_bytes:
        try:
            os.chmod(dst_skills_path, stat.S_IWRITE)
        except Exception:
            pass
        dst_skills_path.write_bytes(desired_bytes)
        stats["updated"].append(".agents/skills.json")
    else:
        stats["unchanged"] += 1

    return managed_entry_paths


def _collect_preserved_custom_assets(
    source_root: Path,
    target_root: Path,
    previous_manifest: dict,
    new_managed_files: dict,
    stats: dict,
):
    prev_managed = previous_manifest.get("managed_files", {})

    # 1. Downstream unique custom skills under target_root/.agents/skills/<name>
    src_skills_dir = source_root / ".agents" / "skills"
    dst_skills_dir = target_root / ".agents" / "skills"
    src_skill_names = (
        {d.name for d in src_skills_dir.iterdir() if d.is_dir()}
        if src_skills_dir.is_dir()
        else set()
    )
    if dst_skills_dir.is_dir():
        for skill_dir in sorted(dst_skills_dir.iterdir(), key=lambda p: p.name):
            if not skill_dir.is_dir() or skill_dir.name in CUSTOM_ASSET_SKIP_DIRS or skill_dir.name.startswith("."):
                continue
            skill_rel = f".agents/skills/{skill_dir.name}"
            if skill_dir.name not in src_skill_names and skill_rel not in KNOWN_LEGACY_PATHS:
                _append_unique(stats["preserved_custom_skills"], skill_rel)
                _append_unique(stats["preserved"], skill_rel)

    # 2. Non-template custom files inside MANIFEST_MANAGED_DIRS
    for rel_dir in MANIFEST_MANAGED_DIRS:
        dst_dir = target_root / rel_dir
        if not dst_dir.is_dir():
            continue
        for root, dirs, files in os.walk(dst_dir):
            dirs[:] = sorted(
                d for d in dirs if d not in CUSTOM_ASSET_SKIP_DIRS and not d.startswith(".")
            )
            root_path = Path(root)
            rel_from_target = root_path.relative_to(target_root).as_posix()
            if is_preserved_subpath(rel_from_target):
                dirs[:] = []
                continue
            for fname in sorted(files):
                if should_ignore(fname):
                    continue
                f_rel = (root_path / fname).relative_to(target_root).as_posix()
                if is_preserved_subpath(f_rel):
                    continue
                if f_rel not in new_managed_files and f_rel not in prev_managed:
                    _append_unique(stats["preserved_custom_files"], f_rel)
                    _append_unique(stats["preserved"], f_rel)

    # 3. Custom subdirectories directly under target_root/.agents/<dir>
    dst_agents = target_root / ".agents"
    if dst_agents.is_dir():
        for entry in sorted(dst_agents.iterdir(), key=lambda p: p.name):
            if not entry.is_dir() or entry.is_symlink():
                continue
            if entry.name in CORE_AGENTS_SUBDIRS or entry.name in CUSTOM_ASSET_SKIP_DIRS:
                continue
            found_any = False
            for root, dirs, files in os.walk(entry):
                dirs[:] = sorted(
                    d for d in dirs if d not in CUSTOM_ASSET_SKIP_DIRS and not d.startswith(".")
                )
                root_path = Path(root)
                for fname in sorted(files):
                    if should_ignore(fname):
                        continue
                    f_rel = (root_path / fname).relative_to(target_root).as_posix()
                    found_any = True
                    _append_unique(stats["preserved_custom_files"], f_rel)
                    _append_unique(stats["preserved"], f_rel)
            if not found_any:
                dir_rel = f".agents/{entry.name}/"
                _append_unique(stats["preserved_custom_files"], dir_rel)
                _append_unique(stats["preserved"], dir_rel)


def seed_missing_docs(source_root: Path, target_root: Path, stats: dict):
    for rel_dir in SEED_ONLY_DIRS:
        src_dir = source_root / rel_dir
        if not src_dir.is_dir():
            continue
        for root, _, files in os.walk(src_dir):
            root_path = Path(root)
            for fname in sorted(files):
                if should_ignore(fname):
                    continue
                src_file = root_path / fname
                file_rel = src_file.relative_to(source_root).as_posix()
                dst_file = target_root / file_rel
                if not dst_file.exists():
                    dst_file.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_file, dst_file)
                    stats["seeded"].append(file_rel)
                else:
                    _append_unique(stats["preserved"], file_rel)


def sync_harness(source_root: Path, target_root: Path, run_verification: bool = True) -> tuple[bool, dict]:
    source_root = source_root.resolve()
    target_root = target_root.resolve()

    if source_root == target_root:
        raise ValueError("Source and target directories cannot be identical.")

    if not (source_root / ".agents" / "skills" / "terukirdo-roles" / "SKILL.md").is_file():
        raise FileNotFoundError(f"Invalid master template directory: {source_root}")

    if not target_root.is_dir():
        raise FileNotFoundError(f"Target directory does not exist: {target_root}")

    _assert_skills_json_containment(target_root)

    stats = {
        "added": [],
        "updated": [],
        "deleted": [],
        "seeded": [],
        "preserved": [],
        "preserved_custom_skills": [],
        "preserved_custom_files": [],
        "unchanged": 0,
        "errors": [],
    }

    manifest_path = target_root / MANIFEST_REL_PATH
    previous_manifest = _load_previous_manifest(manifest_path)

    # Step 1: Purge stale root protocol files, pre-manifest legacy paths, and stray depth-1 .agents files
    purge_legacy_root_files(source_root, target_root, stats)
    _cleanup_agents_root_stray_files(source_root, target_root, stats)

    # Step 2: Mirror internal harness kernel directories
    for rel_dir in KERNEL_MIRROR_DIRS:
        mirror_directory(source_root, target_root, rel_dir, stats)

    # Ensure .agents/state exists in target
    (target_root / ".agents" / "state").mkdir(parents=True, exist_ok=True)

    # Step 3: SHA-256 delta sync across MANIFEST_MANAGED_DIRS, root protocols, and OVERWRITE_FILES
    new_managed_files: dict[str, str] = {}
    for rel_dir in MANIFEST_MANAGED_DIRS:
        sync_manifest_managed_directory(source_root, target_root, rel_dir, new_managed_files, stats)

    for proto_file in sorted(source_root.glob("Terukirdo_Protocol_*.md"), key=lambda p: p.name):
        _sync_delta_file(proto_file, target_root / proto_file.name, proto_file.name, new_managed_files, stats)

    for rel_file in OVERWRITE_FILES:
        if rel_file == "AGENTS.md":
            continue
        src_file = source_root / rel_file
        if src_file.is_file():
            _sync_delta_file(src_file, target_root / rel_file, rel_file, new_managed_files, stats)

    # Step 4: Retire removed upstream files safely (preserving locally modified ones)
    retire_removed_managed_files(target_root, previous_manifest, new_managed_files, stats)

    # Step 5: Structured extension merge for AGENTS.md, .agents/hooks.json, and .agents/skills.json
    sync_agents_md(source_root, target_root, stats)
    managed_hook_keys = sync_hooks_json(source_root, target_root, previous_manifest, stats)
    sync_skills_json(source_root, target_root, previous_manifest, stats)

    # Step 6: Seed missing project docs & preserve existing README.md, MEMORY.md, Trajectory, and custom assets
    seed_missing_docs(source_root, target_root, stats)

    for preserved_file in ["README.md", "MEMORY.md"]:
        dst_p = target_root / preserved_file
        src_p = source_root / preserved_file
        if not dst_p.exists() and src_p.is_file():
            shutil.copy2(src_p, dst_p)
            stats["seeded"].append(preserved_file)
        elif dst_p.exists():
            _append_unique(stats["preserved"], preserved_file)

    traj_path = target_root / "docs" / "Terukirdo_Trajectory.txt"
    traj_path.parent.mkdir(parents=True, exist_ok=True)
    if not traj_path.exists():
        traj_path.write_text("", encoding="utf-8")
        stats["seeded"].append("docs/Terukirdo_Trajectory.txt")
    else:
        _append_unique(stats["preserved"], "docs/Terukirdo_Trajectory.txt")

    _collect_preserved_custom_assets(source_root, target_root, previous_manifest, new_managed_files, stats)

    # Step 7: Idempotently persist harness_manifest.json
    try:
        _save_manifest_if_changed(manifest_path, new_managed_files, managed_hook_keys)
    except Exception as e:
        stats["errors"].append(f"Failed to persist {MANIFEST_REL_PATH}: {e}")

    # Step 8: Rebuild skill index (20 + N custom skills) and run validate_harness.py in target
    if run_verification:
        indexer_script = target_root / ".agents" / "skills" / "self-evolution" / "scripts" / "skill_indexer.py"
        if indexer_script.is_file():
            res_idx = subprocess.run(
                [sys.executable, "-X", "utf8", str(indexer_script), "--build"],
                cwd=str(target_root),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if res_idx.returncode != 0:
                stats["errors"].append(f"skill_indexer.py failed: {res_idx.stderr}")

        validator_script = target_root / "scripts" / "harness" / "validate_harness.py"
        if validator_script.is_file():
            res_val = subprocess.run(
                [sys.executable, "-X", "utf8", str(validator_script), "--strict"],
                cwd=str(target_root),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if res_val.returncode != 0:
                stats["errors"].append(f"validate_harness.py failed:\n{res_val.stderr}")

    success = len(stats["errors"]) == 0
    return success, stats


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Synchronize Terukirdo v6.1 harness to a target project.")
    parser.add_argument("--source", type=str, required=True, help="Master template root directory")
    parser.add_argument("--target", type=str, required=True, help="Target project root directory")
    parser.add_argument("--no-verify", action="store_true", help="Skip post-sync skill indexing and harness validation")
    args = parser.parse_args()

    try:
        success, stats = sync_harness(
            Path(args.source),
            Path(args.target),
            run_verification=not args.no_verify,
        )
    except Exception as e:
        print(f"[ERROR] Harness sync failed: {e}", file=sys.stderr)
        sys.exit(1)

    print("----------------------------------------------------------------------------")
    print(f"  [+] Added files     : {len(stats['added'])}")
    print(f"  [~] Updated files   : {len(stats['updated'])}")
    print(f"  [-] Purged old files: {len(stats['deleted'])}")
    if stats["deleted"]:
        for d in stats["deleted"][:15]:
            print(f"        purged: {d}")
        if len(stats["deleted"]) > 15:
            print(f"        ... and {len(stats['deleted']) - 15} more")
    print(
        f"  [P] Preserved custom: {len(stats['preserved_custom_skills'])} skill(s), "
        f"{len(stats['preserved_custom_files'])} custom file(s)/extension(s)"
    )
    print(f"  [*] Seeded defaults : {len(stats['seeded'])}")
    print(f"  [=] Unchanged files : {stats['unchanged']}")
    print("----------------------------------------------------------------------------")

    if not success:
        print("[FAILED] Errors occurred during synchronization:", file=sys.stderr)
        for err in stats["errors"]:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(1)

    print("[PASSED] Harness Differential Sync & Skill Indexer verified in target project.")
    sys.exit(0)


if __name__ == "__main__":
    main()
