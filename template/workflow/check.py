"""Run the safety checks and any project unit tests in this checkout."""
from pathlib import Path
import subprocess
import sys

for path in ("workflow/shell/hooks","tests"):
    if Path(path).is_dir():
        subprocess.run([sys.executable,"-B","-m","unittest","discover","-s",path],check=True)
