#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Generate a local feed entry for an already signature-verified full OTA."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import zipfile


def read_props(data):
    return dict(row.split("=", 1) for row in data.decode().splitlines()
                if "=" in row and not row.startswith("#"))


def required(condition, message):
    if not condition:
        raise ValueError(message)


def check_snapshots(ota, partitions):
    if partitions.get("virtual_ab") != "true":
        return
    required(partitions.get("virtual_ab_compression") == "true",
             "This platform requires userspace snapshots. Enable Virtual A/B compression.")
    with ota.open("payload.bin") as stream:
        header = stream.read(24)
        required(len(header) == 24, "Missing A/B payload header")
        magic, version, size, _ = struct.unpack(">4sQQI", header)
        required(magic == b"CrAU" and version == 2 and 0 < size <= 64 << 20,
                 "Invalid A/B payload header")
        manifest = stream.read(size)
        required(len(manifest) == size, "Incomplete A/B payload manifest")

    # Inspect the generated payload too. Release tools can override the product settings.
    root = Path(__file__).resolve().parents[4]
    proto = root / "system/update_engine/update_metadata.proto"
    decoded = subprocess.run(
        ["aprotoc", "--decode=chromeos_update_engine.DeltaArchiveManifest",
         "-I", str(proto.parent), str(proto)],
        input=manifest, stdout=subprocess.PIPE, check=True,
    ).stdout
    dynamic = re.search(rb"^dynamic_partition_metadata \{\n(.*?)^\}", decoded, re.M | re.S)
    required(dynamic and all(re.search(rb"^  " + field + rb": true$", dynamic[1], re.M)
                             for field in (b"snapshot_enabled", b"vabc_enabled")),
             "OTA payload does not enable userspace snapshots")


def write_feed(feed, entry):
    feed.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=feed.parent, delete=False) as temp:
        json.dump([entry], temp, indent=2)
        temp.write("\n")
    os.replace(temp.name, feed)


def generate(target_files, package, output, checkout=None):
    with zipfile.ZipFile(target_files) as target:
        props = read_props(target.read("SYSTEM/build.prop"))
        partitions = read_props(target.read("META/dynamic_partitions_info.txt")) \
            if "META/dynamic_partitions_info.txt" in target.namelist() else {}
        if "META/misc_info.txt" in target.namelist():
            info = read_props(target.read("META/misc_info.txt"))
            if info.get("virtual_ab") == "true":
                required(partitions.get("virtual_ab") == "true", "Missing Virtual A/B metadata")
        has_store = any(n.endswith("/Phonesky.apk") for n in target.namelist())
    device = props["ro.aospa.device"]
    branch = props["ro.aospa.version.major"]
    channel = props["ro.aospa.build.variant"]
    flavor = props["ro.aospa.build.flavor"]
    required(channel in ("official", "stable"), "Unofficial release type")
    required(flavor in ("gapps", "vanilla"), "Unsupported flavor")
    required((flavor == "gapps") == has_store, "Build flavor disagrees with the product")
    required(all(re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", part)
                 for part in (device, branch)), "Invalid device or release name")
    prefix = re.escape(f"ArcvelleOS-{branch}-{channel}-")
    suffix = re.escape(f"-{flavor}.zip")
    required(re.fullmatch(prefix + r"(?:[a-zA-Z0-9_.]+-)?" + re.escape(device) +
                          r"-[0-9]{8}" + suffix, package.name), "Not a full channel ZIP")
    with zipfile.ZipFile(package) as ota:
        meta = read_props(ota.read("META-INF/com/android/metadata"))
        required(meta["ota-type"] in ("AB", "BLOCK") and
                 not any(k in meta for k in ("pre-build", "pre-build-incremental",
                                              "ota-downgrade", "ota-wipe", "spl-downgrade")),
                 "Only full non-wiping upgrades can be published")
        required(device in meta["pre-device"].split("|"), "Wrong OTA device")
        required(meta["post-timestamp"] == props["ro.build.date.utc"] and
                 meta["post-build-incremental"] == props["ro.build.version.incremental"],
                 "Different OTA and target build")
        if meta["ota-type"] == "AB":
            required("payload.bin" in ota.namelist(), "Missing payload")
            required(ota.getinfo("payload.bin").compress_type == zipfile.ZIP_STORED,
                     "A/B payload must be stored without ZIP compression")
            check_snapshots(ota, partitions)
    folder = f"{branch}/{device}" + ("/vanilla" if flavor == "vanilla" else "")
    sha = hashlib.sha256()
    with package.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 << 20), b""):
            sha.update(chunk)
    entry = {
        "branch": branch, "device": device, "flavor": flavor, "type": channel,
        "datetime": int(meta["post-timestamp"]), "version": props["ro.aospa.version"],
        "files": [{
            "filename": package.name, "size": package.stat().st_size,
            "sha256": sha.hexdigest(), "os_sdk_level": int(meta["post-sdk-level"]),
            "os_patch_level": meta["post-security-patch-level"],
            "url": f"https://downloads.sourceforge.net/project/arcvelleos/{folder}/{package.name}",
        }],
    }
    feed = output / device / f"{flavor}.json"
    write_feed(feed, entry)
    if checkout is not None:
        if not (checkout / ".git").exists():
            print("OTA checkout missing. Run repo sync OTA to update local feeds.")
        else:
            local = checkout / device / feed.name
            required(not (checkout.is_symlink() or local.parent.is_symlink() or
                          local.is_symlink()), "Unexpected symlink in OTA checkout")
            write_feed(local, entry)
            print("Local OTA feed (unpublished):", local)
    print("OTA feed draft:", feed)
    print("Upload and verify the ZIP first:", entry["files"][0]["url"])
    return feed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target_files", type=Path)
    parser.add_argument("ota", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--checkout", type=Path, help="Local OTA repository")
    args = parser.parse_args()
    generate(args.target_files, args.ota, args.output, args.checkout)
