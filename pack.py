from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from shutil import copytree
base=Path("dist/TranskriptStudio")
copytree("resources",base/"resources",dirs_exist_ok=True)
with ZipFile("studio.zip","w",ZIP_DEFLATED,compresslevel=3) as z:
 for f in base.rglob("*"):
  if f.is_file(): z.write(f,f.relative_to(base))
