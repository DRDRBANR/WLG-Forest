"""Use Execute Python Script outside Play to import only the seated ranger."""
from pathlib import Path
import runpy


if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("import_cast.py")))["build"](("Ranger",))
