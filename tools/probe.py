"""Builds and runs tests/probe.cpp with the SDK's zig:  python tools/probe.py [--check]
--check builds it with address-style safety checks (-O1 -fsanitize=undefined -fstack-protector-all)."""
import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sdk = root.parents[1]
os.chdir(root)
os.environ.setdefault("ZIG_GLOBAL_CACHE_DIR", str(sdk / ".sdk-tools" / "zig-cache"))
os.environ.setdefault("ZIG_LOCAL_CACHE_DIR", str(root / "build" / "zig-cache"))
checked = "--check" in sys.argv
exe = root / "build/tmp" / ("probe_checked.exe" if checked else "probe.exe")
exe.parent.mkdir(parents=True, exist_ok=True)
zig = next((sdk / ".sdk-tools" / "zigenv").rglob("zig.exe" if os.name == "nt" else "zig"))
flags = ["-O1", "-fsanitize=undefined", "-fstack-protector-all", "-fno-sanitize-recover=all"] if checked else ["-O3"]
subprocess.run([str(zig), "c++", "-std=c++17", *flags, "-I", str(sdk / "framework"), "-I", "src", "tests/probe.cpp", "-o", str(exe)], check=True)
os.environ["MPC_PLUGIN_FOLDER"] = str(root)
(root / "build/demos").mkdir(exist_ok=True)
sys.exit(subprocess.run([str(exe)] + [a for a in sys.argv[1:] if a != "--check"]).returncode)
