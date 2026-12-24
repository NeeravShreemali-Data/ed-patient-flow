"""Rebuild every output from the seed files. About 2 minutes."""
import subprocess
import sys

STEPS = [["build_db"], ["forecast"], ["analysis"], ["commentary.evaluate", "--model", "template"], ["powerbi"], ["charts"]]

for step, *args in STEPS:
    print(f"\n== {step}", flush=True)
    subprocess.run([sys.executable, "-m", f"src.edflow.{step}", *args], check=True)
