"""Runs every test in this folder and says which one fails: python tests/all.py"""
import glob, os, subprocess, sys

H = os.path.dirname(os.path.abspath(__file__))
if __name__ == "__main__":
    bad = []
    for path in sorted(glob.glob(os.path.join(H, "test_*.py"))):
        name = os.path.basename(path)[5:-3]
        p = subprocess.run([sys.executable, "-X", "utf8", path], cwd=os.path.dirname(H), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        print(f"{name}: {'ok' if p.returncode == 0 else 'FAILED'}", flush=True)
        if p.returncode:
            bad.append(name); print("    " + "\n    ".join(p.stdout.strip().split("\n")[-12:]))
    print("all tests passed" if not bad else f"failed: {', '.join(bad)}")
    sys.exit(bool(bad))
