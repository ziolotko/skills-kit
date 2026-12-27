"""Compares what each SwiftPM target imports with what its Package.swift declares.

Usage: python3 -I check-imports.py <package folder>...
Reads the package graph from `swift package describe --type json` (so any manifest style works)
and prints `undeclared` (imported, not declared) and `unused` (declared, never imported) per target.
System and toolchain modules are ignored.
"""
import json
import pathlib
import re
import subprocess
import sys

SYSTEM = {
    "Foundation", "SwiftUI", "UIKit", "Observation", "Testing", "XCTest", "CoreText", "CoreGraphics",
    "ImageIO", "UniformTypeIdentifiers", "PhotosUI", "Photos", "Synchronization", "os", "OSLog",
    "CoreFoundation", "Combine", "AVFoundation", "CoreImage", "Darwin", "Dispatch",
    "_Concurrency", "StoreKit", "WebKit", "MapKit", "CryptoKit", "Security", "PackageDescription",
    "CompilerPluginSupport", "CoreTransferable",
}
IMPORT = re.compile(
    r"\s*(?:@testable\s+|@_exported\s+|public\s+|internal\s+)*import\s+(?:struct\s+|enum\s+|class\s+)?([A-Za-z0-9_]+)"
)


def describe(package: pathlib.Path) -> dict:
    result = subprocess.run(
        ["swift", "package", "describe", "--type", "json"],
        cwd=package,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def imports(folder: pathlib.Path) -> set[str]:
    found = set()
    for file in folder.rglob("*.swift"):
        for line in file.read_text().splitlines():
            match = IMPORT.match(line)
            if match:
                found.add(match.group(1))
    return found


problems = 0
for package in map(pathlib.Path, sys.argv[1:]):
    targets = describe(package)["targets"]
    # A library depends on its macro plugin without importing it: that is how a macro is attached.
    macros = {target["name"] for target in targets if target.get("type") == "macro"}
    for target in targets:
        declared = set(target.get("target_dependencies") or []) | set(target.get("product_dependencies") or [])
        used = imports(package / target["path"]) - SYSTEM - {target["name"]}
        undeclared = sorted(used - declared)
        unused = sorted(declared - used - macros)
        if undeclared or unused:
            problems += 1
            print(f"{package.name}/{target['name']}: undeclared={undeclared} unused={unused}")
sys.exit(1 if problems else 0)
