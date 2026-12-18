"""Hydrate private frozen inputs from a restored R17E workspace and compile native code."""
import argparse,hashlib,json,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('workspace',type=Path);a=p.parse_args();target=ROOT/'runtime/science';target.parent.mkdir(exist_ok=True)
 if target.exists():raise ValueError('runtime/science already exists')
 pins=json.loads((ROOT/'tools/science_asset_pins.json').read_text())
 with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
  dst=Path(tmp)/'science';shutil.copytree(ROOT/'science',dst)
  for name,h in pins.items():
   src=a.workspace/name
   if hashlib.sha256(src.read_bytes()).hexdigest()!=h:raise ValueError('Asset mismatch '+name)
   dest=dst/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest)
  native=dst/'r14c_work/native';subprocess.run(['sh','build_native.sh'],cwd=native,check=True);dst.rename(target)
 print('Prepared authenticated private science runtime')
if __name__=='__main__':main()
