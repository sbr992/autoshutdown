"""Build the portable egg in the current checkout, independent of old builds."""
from email.parser import BytesParser
from pathlib import Path
from shutil import copytree, copy2
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
with TemporaryDirectory() as temp:
    stage = Path(temp)
    for name in ("setup.py", "LICENSE"):
        copy2(root / name, stage)
    copytree(root / "autoshutdown", stage / "autoshutdown")
    run([sys.executable, "setup.py", "bdist_egg"], cwd=stage, check=True)
    egg, = (stage / "dist").glob("*.egg")
    with ZipFile(egg, "a", compression=ZIP_DEFLATED) as archive:
        info = BytesParser().parsebytes(archive.read("EGG-INFO/PKG-INFO"))
        for name in ("LICENSE", "setup.py"):
            if name not in archive.namelist():
                archive.write(stage / name, name)
    target = root / ("AutoShutdown-" + info["Version"] + ".egg")
    copy2(egg, target)
    print("Built", target)
