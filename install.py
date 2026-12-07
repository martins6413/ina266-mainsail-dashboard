#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 INA266 Power Dashboard contributors
import argparse
import json
import os
import re
import shutil
import stat
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


EXPECTED_VERSION = "v2.19.0"
PANEL_COMPONENT_MARKER = "Ina226PowerPanel:window.__ina266PowerPanelComponent"
PANEL_REGISTRATION_MARKER = (
    "TemperaturePanel:HS,WebcamPanel:WS,"
    + PANEL_COMPONENT_MARKER
    + "}})],GS);"
)
MAIN_BUNDLE_PATTERN = re.compile(
    r'(<script\b[^>]*\btype="module"[^>]*\bsrc=")([^"]*?/assets/index-[^"]+\.js(?:\?[^"]*)?)("[^>]*></script>)'
)
CUSTOM_SCRIPT_PATTERN = re.compile(
    r'^[ \t]*<script defer src="/ina266-dashboard\.js(?:\?v=[^"]*)?"></script>[ \t]*(?:\r?\n)?',
    re.MULTILINE,
)
PATCHES = (
    (
        "let d=[...lt];return",
        "let d=[...lt,`ina226-power`];return",
    ),
    (
        "getPanelName(e){",
        "getPanelName(e){if(e===`ina226-power`)return`INA266 Power`;",
    ),
    (
        "TemperaturePanel:HS,WebcamPanel:WS}})],GS);",
        "TemperaturePanel:HS,WebcamPanel:WS,Ina226PowerPanel:window.__ina266PowerPanelComponent}})],GS);",
    ),
)


def fail(message):
    raise RuntimeError(message)


def patch_bundle(bundle):
    if PANEL_COMPONENT_MARKER in bundle:
        if (
            "let d=[...lt,`ina226-power`];return" in bundle
            and "getPanelName(e){if(e===`ina226-power`)" in bundle
            and PANEL_REGISTRATION_MARKER in bundle
        ):
            return bundle, False
        fail("The dashboard bundle contains a partial INA266 patch; refusing to continue.")

    result = bundle
    for anchor, replacement in PATCHES:
        count = result.count(anchor)
        if count != 1:
            fail(
                f"Expected exactly one bundle anchor {anchor!r}, found {count}. "
                "This Mainsail bundle is unsupported; no files were changed."
            )
        result = result.replace(anchor, replacement, 1)
    return result, True


def patch_index(html):
    matches = list(MAIN_BUNDLE_PATTERN.finditer(html))
    if len(matches) != 1:
        fail(
            "Expected exactly one Mainsail index bundle script; "
            "the installed index.html layout is unsupported."
        )

    custom_matches = list(CUSTOM_SCRIPT_PATTERN.finditer(html))
    if len(custom_matches) > 1:
        fail("Found more than one INA dashboard script tag in index.html.")

    result = CUSTOM_SCRIPT_PATTERN.sub("", html)
    main = MAIN_BUNDLE_PATTERN.search(result)
    if main is None:
        fail("Could not locate the Mainsail module script after removing the old panel tag.")

    bundle_parts = urlsplit(main.group(2))
    bundle_query = urlencode([
        (key, value)
        for key, value in parse_qsl(bundle_parts.query, keep_blank_values=True)
        if key != "ina266-panel"
    ])
    bundle_src = urlunsplit(bundle_parts._replace(query=bundle_query))
    replacement = (
        main.group(1)
        + bundle_src
        + main.group(3)
    )
    result = result[:main.start()] + replacement + result[main.end():]

    main = MAIN_BUNDLE_PATTERN.search(result)
    if main is None:
        fail("Could not locate the Mainsail module script for ordering.")
    tag = '<script defer src="/ina266-dashboard.js?v=4"></script>\n      '
    result = result[:main.start()] + tag + result[main.start():]
    return result


def read_install_files(root, package_script):
    release_path = root / "release_info.json"
    index_path = root / "index.html"
    if not release_path.is_file() or not index_path.is_file():
        fail(f"{root} does not look like a Mainsail static installation.")

    try:
        release = json.loads(release_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"Could not read {release_path}: {error}")
    version = release.get("version")
    if version != EXPECTED_VERSION:
        fail(
            f"Unsupported Mainsail version {version!r}; "
            f"this package requires {EXPECTED_VERSION}."
        )

    html = index_path.read_text(encoding="utf-8")
    match = MAIN_BUNDLE_PATTERN.search(html)
    if match is None:
        fail("Could not locate the Mainsail JavaScript bundle in index.html.")
    bundle_path = root / match.group(2).split("?", 1)[0].lstrip("/")
    if not bundle_path.is_file():
        fail(f"Mainsail bundle not found: {bundle_path}")
    if not package_script.is_file():
        fail(f"Package panel script not found: {package_script}")

    bundle = bundle_path.read_text(encoding="utf-8")
    patched_bundle, bundle_changed = patch_bundle(bundle)
    patched_html = patch_index(html)
    script = package_script.read_text(encoding="utf-8")
    if "window.__ina266PowerPanelComponent" not in script:
        fail("The package panel script does not define the expected component.")

    return {
        "bundle_path": bundle_path,
        "bundle": patched_bundle,
        "bundle_changed": bundle_changed,
        "html_path": index_path,
        "html": patched_html,
        "html_changed": patched_html != html,
        "script_path": root / "ina266-dashboard.js",
        "script": script,
        "script_changed": (
            not (root / "ina266-dashboard.js").is_file()
            or (root / "ina266-dashboard.js").read_text(encoding="utf-8") != script
        ),
    }


def atomic_write(path, content):
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    temp = path.with_name(path.name + ".ina266-tmp")
    temp.write_text(content, encoding="utf-8")
    os.chmod(temp, mode)
    os.replace(temp, path)


def create_backup(root, files):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup_dir = root / ".ina266-backups" / stamp
    backup_dir.mkdir(parents=True, exist_ok=False)
    entries = []
    for source in files:
        if source.exists():
            shutil.copy2(source, backup_dir / source.name)
            entries.append(source.name)
    (backup_dir / "manifest.json").write_text(
        json.dumps({"files": entries}, indent=2) + "\n",
        encoding="utf-8",
    )
    return backup_dir


def install(root, package_script):
    planned = read_install_files(root, package_script)
    backups = create_backup(
        root,
        [planned["html_path"], planned["bundle_path"], planned["script_path"]],
    )

    try:
        atomic_write(planned["script_path"], planned["script"])
        if planned["bundle_changed"]:
            atomic_write(planned["bundle_path"], planned["bundle"])
        atomic_write(planned["html_path"], planned["html"])
    except OSError:
        for name in ("index.html", planned["bundle_path"].name, "ina266-dashboard.js"):
            backup = backups / name
            destination = root / name if name == "index.html" or name == "ina266-dashboard.js" else planned["bundle_path"]
            if backup.exists():
                shutil.copy2(backup, destination)
        raise

    print(f"Installed native INA266 Power panel for Mainsail {EXPECTED_VERSION}.")
    print(f"Backup: {backups}")
    print("Hard-refresh Mainsail in the browser, then use Settings → Dashboard.")


def rollback(root, backup_dir):
    backup_dir = backup_dir.resolve()
    expected_parent = (root / ".ina266-backups").resolve()
    if backup_dir.parent != expected_parent:
        fail(f"Rollback directory must be directly inside {expected_parent}.")

    manifest_path = backup_dir / "manifest.json"
    if not manifest_path.is_file():
        fail(f"Backup manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    names = manifest.get("files", [])
    allowed = {"index.html", "ina266-dashboard.js"}
    bundle_names = set(re.findall(r"index-[^/]+\.js", " ".join(names)))
    if not set(names).issubset(allowed | bundle_names):
        fail("Backup manifest contains unexpected file names; refusing rollback.")

    for name in names:
        source = backup_dir / name
        if not source.is_file():
            fail(f"Backup file missing: {source}")
        if name in allowed:
            destination = root / name
        else:
            destination = root / "assets" / name
        shutil.copy2(source, destination)

    print(f"Restored files from {backup_dir}. Hard-refresh Mainsail in the browser.")


def main():
    parser = argparse.ArgumentParser(description="Install or check the native INA266 Mainsail panel.")
    parser.add_argument("--root", type=Path, default=Path("/home/pi/mainsail"))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Check compatibility without writing files.")
    mode.add_argument("--install", action="store_true", help="Back up and install the panel.")
    mode.add_argument("--rollback", type=Path, help="Restore a backup directory created by this installer.")
    args = parser.parse_args()
    root = args.root.resolve()

    try:
        if args.rollback:
            rollback(root, args.rollback)
            return 0
        planned = read_install_files(root, Path(__file__).with_name("ina266-dashboard.js"))
        if args.check:
            print(f"Mainsail {EXPECTED_VERSION}: bundle anchors and panel script are compatible.")
            if (
                not planned["bundle_changed"]
                and not planned["html_changed"]
                and not planned["script_changed"]
            ):
                print("The native panel patch is already installed.")
            return 0
        install(root, Path(__file__).with_name("ina266-dashboard.js"))
        return 0
    except (OSError, RuntimeError, json.JSONDecodeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
