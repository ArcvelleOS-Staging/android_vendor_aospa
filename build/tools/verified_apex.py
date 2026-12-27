#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reuse only verified, already signed in-tree APEXes during the OTA signing pass."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import zipfile


def run(*cmd):
    return subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT)


def check_container(path, certificate):
    expected = hashlib.sha256(ssl.PEM_cert_to_DER_cert(certificate.read_text())).hexdigest()
    result = run("apksigner", "verify", "--min-sdk-version", "29", "--print-certs", path)
    if re.findall(r"certificate SHA-256 digest: ([0-9a-f]+)", result) != [expected]:
        raise ValueError("unexpected container signer")


def unpack(archive, name, output):
    with archive.open(name) as source, output.open("xb") as dest:
        shutil.copyfileobj(source, dest)


def check_apex(job):
    target, entry, keys, meta = job
    name = meta["name"]
    cert = Path(meta["container_certificate"])
    if cert.parent.resolve() != keys or meta.get("sign_tool"):
        return
    try:
        with tempfile.TemporaryDirectory(prefix="arc-apex-") as temp:
            temp = Path(temp)
            apex = temp / "module.apex"
            with zipfile.ZipFile(target) as package:
                if entry.endswith(".capex"):
                    compressed = temp / "module.capex"
                    unpack(package, entry, compressed)
                    check_container(compressed, cert)
                    with zipfile.ZipFile(compressed) as capex:
                        unpack(capex, "original_apex", apex)
                else:
                    unpack(package, entry, apex)
            check_container(apex, cert)
            image = temp / "payload.img"
            with zipfile.ZipFile(apex) as module:
                if module.read("apex_pubkey") != Path(meta["public_key"]).read_bytes():
                    raise ValueError("unexpected payload key")
                unpack(module, "apex_payload.img", image)
            run("avbtool", "verify_image", "--image", image, "--key", meta["private_key"])
            # The release tools also sign APKs inside a payload. Leave these to them.
            contents = temp / "contents"
            contents.mkdir()
            run("deapexer", "--debugfs_path", shutil.which("debugfs_static") or "debugfs_static",
                "--fsckerofs_path", shutil.which("fsck.erofs") or "fsck.erofs",
                "extract", apex, contents)
            if any(contents.rglob("*.apk")):
                return
        return name
    except (KeyError, ValueError, OSError, zipfile.BadZipFile, subprocess.CalledProcessError):
        print(f"{name}: use normal APEX signing", file=sys.stderr)


def verified(target, keys):
    if keys != Path("vendor/arcvelle-priv/keys").resolve():
        return []
    with zipfile.ZipFile(target) as z:
        misc = z.read("META/misc_info.txt").decode().splitlines()
        if "default_system_dev_certificate=vendor/arcvelle-priv/keys/releasekey" not in misc:
            return []
        entries = {}
        for filename in z.namelist():
            if not filename.endswith((".apex", ".capex")):
                continue
            name = Path(filename).stem + ".apex"
            entries.setdefault(name, []).append(filename)
        jobs = []
        names = set()
        for line in z.read("META/apexkeys.txt").decode().splitlines():
            row = dict(re.findall(r'(\w+)="([^"]*)"', line))
            name = row.get("name", "")
            if not re.fullmatch(r"[\w.-]+\.apex", name) or len(entries.get(name, [])) != 1:
                continue
            if name in names:
                return []
            names.add(name)
            if any(row.get(k) in (None, "", "PRESIGNED") for k in
                   ("private_key", "public_key", "container_certificate")):
                continue
            jobs.append((target, entries[name][0], keys, row))
    with ThreadPoolExecutor(max_workers=4) as pool:
        return sorted(filter(None, pool.map(check_apex, jobs)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target_files", type=Path)
    parser.add_argument("keys_dir", type=Path)
    args = parser.parse_args()
    for module in verified(args.target_files, args.keys_dir.resolve()):
        print(module)
