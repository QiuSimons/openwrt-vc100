#!/usr/bin/env python3
"""Resolve OpenWrt releases and name VC100 release assets."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
from artifacts import expected_versions

ROOT = Path(__file__).resolve().parents[1]
ARCH_TARGETS = {"aarch64_generic": "armsr/armv8", "x86_64": "x86/64"}


def latest_sdks(majors):
    requested = list(dict.fromkeys(majors.replace(",", " ").split()))
    if not requested or not all(re.fullmatch(r"[0-9]+", value) for value in requested):
        raise ValueError("Expected OpenWrt majors such as 25 or 24 25")
    tags = subprocess.check_output([
        "git", "ls-remote", "--tags", "--refs",
        "https://github.com/openwrt/openwrt.git",
    ], text=True, timeout=60)
    versions = re.findall(r"refs/tags/v([0-9]+[.][0-9]+[.][0-9]+)$", tags, re.M)
    selected = []
    for major in requested:
        matches = [v for v in versions if v.split(".")[0] == major]
        if not matches:
            raise ValueError("No stable OpenWrt release for major " + major)
        selected.append(max(matches, key=lambda v: tuple(map(int, v.split(".")))))
    return selected


def metadata(root=ROOT):
    version, release = expected_versions(root)["luci-app-vc100"]
    version = version + "-r" + release
    return {"version": version, "release_tag": "vc100_" + version,
            "release_name": "VC100 " + version}


def collect(source, output, arch, sdk):
    if arch not in ARCH_TARGETS or not re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", sdk):
        raise ValueError("Invalid release architecture or SDK version")
    output.mkdir(parents=True, exist_ok=True)
    copied = []
    for path in sorted(source.rglob("*")):
        if path.suffix not in (".apk", ".ipk"):
            continue
        if not path.name.startswith(("vc100-", "vc100_", "luci-app-vc100-", "luci-app-vc100_", "luci-i18n-vc100-")):
            continue
        noarch = path.name.startswith("luci-")
        if noarch and arch != "x86_64":
            continue
        suffix = "" if noarch or arch in path.stem else "-" + arch
        name = (path.stem + suffix + "-openwrt-" + sdk + path.suffix).replace("~", ".")
        shutil.copy2(path, output / name)
        copied.append(name)
    if not copied:
        raise ValueError("No package artifacts found")
    return copied


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    matrix = commands.add_parser("matrix")
    matrix.add_argument("--majors", default="25")
    commands.add_parser("metadata")
    assets = commands.add_parser("collect")
    assets.add_argument("--input", type=Path, required=True)
    assets.add_argument("--output", type=Path, required=True)
    assets.add_argument("--arch", choices=ARCH_TARGETS, required=True)
    assets.add_argument("--sdk", required=True)
    args = parser.parse_args()
    if args.command == "matrix":
        print(json.dumps(latest_sdks(args.majors)))
    elif args.command == "metadata":
        for key, value in metadata().items():
            print(key + "=" + value)
    else:
        for name in collect(args.input, args.output, args.arch, args.sdk):
            print(name)


if __name__ == "__main__":
    main()
