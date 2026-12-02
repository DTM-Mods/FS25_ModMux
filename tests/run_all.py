"""Runs every offline test of FS25_ModMux, each in its own Python process (a fresh fake game and modSettings folder),
and exits non-zero when any of them fails. This is the build's test-command.

Usage: python tests/run_all.py          (needs: pip install lupa)"""
import os
import subprocess
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = ["test_offline.py", "test_specs_core.py", "test_specs_state.py", "test_specs_tabs.py"]


def main():
    failed = []
    for name in TESTS:
        print("== %s" % name, flush=True)
        result = subprocess.run([sys.executable, "-B", os.path.join(HERE, name)], capture_output=True, text=True,
                                encoding="utf-8", errors="replace")
        lines = [line for line in result.stdout.splitlines() if line.startswith("FAIL") or "raised" in line]
        for line in lines + result.stderr.splitlines()[-20:]:
            print("   " + line)
        if result.returncode != 0:
            failed.append(name)
            print("   FAILED (exit %d)" % result.returncode)
        else:
            print("   ok")
    if failed:
        print("\n%d of %d test files failed: %s" % (len(failed), len(TESTS), ", ".join(failed)))
        return 1
    print("\nALL OK: %d test files" % len(TESTS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
