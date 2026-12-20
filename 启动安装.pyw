import runpy
import sys
from pathlib import Path

scripts = Path(__file__).resolve().parent / "scripts"
sys.dont_write_bytecode = True
sys.path.insert(0, str(scripts))
runpy.run_path(str(scripts / "install.py"), run_name="__main__")
