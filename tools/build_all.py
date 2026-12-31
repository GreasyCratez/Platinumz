"""Builds and checks everything:  python tools/build_all.py

sample ROM (only if missing) -> parameters and bank -> native build -> probe (engine tests) -> demos -> skin -> logo check
-> tile and icon -> full SDK build (arm32 + arm64, validator) -> host_sim, preset report, UI previews -> zip.
Levelling the bank is a separate step (python tools/level.py 3): its trims are kept in tools/bank_levels.json."""
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sdk = Path(os.environ.get("MPC_SDK", root.parents[1])).resolve()
hand = sdk / "plugins/GreasyCratez-Handbook"
py = sys.executable
os.environ.setdefault("ZIG_GLOBAL_CACHE_DIR", str(sdk / ".sdk-tools" / "zig-cache"))
os.environ.setdefault("ZIG_LOCAL_CACHE_DIR", str(root / "build" / "zig-cache"))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")


def run(*args, log=None):
    r = subprocess.run([str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode(errors="replace")
    print("> " + " ".join(Path(str(a)).name for a in args) + "\n" + "\n".join(out.splitlines()[-25:]), flush=True)
    if log:
        Path("build/" + log).write_text(out, encoding="utf-8")
    r.check_returncode()
    return out


def main():
    dll = "build/native/platinumz.dll" if os.name == "nt" else "build/native/platinumz.so"
    ext = ".exe" if os.name == "nt" else ""
    Path("build").mkdir(exist_ok=True)
    if not Path("Content/platinumz.rom").exists():
        run(py, "tools/make_content.py")
    run(py, "tools/params.py")
    run(py, "tools/bank.py")
    run(py, sdk / "tools/build.py", root, "--target", "native", log="native.log")
    run(py, "tools/probe.py", log="probe.log")
    run(py, "tools/probe.py", "demos", log="demos.log")
    run(py, "tools/make_skin.py", "build/params.json", "skins", "--preview", "docs/skin-preview", log="skin.log")
    if (hand / "tools/logo_check.py").exists():
        run(py, hand / "tools/logo_check.py", root)
    run(py, "tools/make_art.py")
    run(py, sdk / "tools/make_tile.py", root, "--background", "build/tile_art.png", "--font", "tools/fonts/Montserrat-SemiBold.ttf",
        "--dim", "0.05", "--blur", "0.4", "--accent", "ff606ad0", "--preview", "build/grid.png")
    run(py, sdk / "tools/build.py", root, log="sdk.log")
    run(sdk / ".sdk-tools" / ("host_sim" + ext), dll, "test", "--wav", "build/test.wav", log="host.log")
    run(sdk / ".sdk-tools" / ("preset_report_check" + ext), dll, "--linked", log="preset.log")     # Program and Category fill in the rest
    run(py, sdk / "tools/validate.py", "build/GreasyCratez - VST - Platinumz", log="validate.log")
    run(py, sdk / "tools/preview_ui.py", root, log="preview.log")
    run(py, sdk / "tools/package.py", root)
    ver = json.loads(Path("plugin.json").read_text(encoding="utf-8"))["version"]
    with zipfile.ZipFile("dist/platinumz-%s-mpc.zip" % ver) as z:
        assert z.testzip() is None
        for arch in ("arm32", "arm64"):
            assert any(n.endswith("VST/platinumz-%s.so" % arch) for n in z.namelist())
        assert any(n.endswith("Content/platinumz.rom") for n in z.namelist())
    print("Platinumz: build and checks complete.")


if __name__ == "__main__":
    main()
