"""Conservative public-tree guard, not legal or exhaustive secret review."""
import argparse, hashlib, re, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ALLOW={'.py','.cpp','.sh','.mjs','.html','.md','.txt','.json','.yml','.yaml','.sha256','.css','.js'}
JSON={'docs/release_audit.json','docs/science_qualification.json','docs/public_audit.json','tools/release_pin.json','tools/science_asset_pins.json','tools/final_source_pins.json','tools/latest_source_pins.json'}
SPECIAL={'.gitignore','MANIFEST.sha256','figures/method.svg','figures/evaluation.svg'}
SECRET=re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[A-Z0-9]{16}|sk-[A-Za-z0-9_-]{30,}')
def check(paths):
 errors=[]
 for name in paths:
  p=ROOT/name
  if p.is_symlink() or not p.is_file(): errors.append(f'Not regular file: {name}'); continue
  if any(x in {'runtime','data','assets','inputs','__pycache__','.venv'} for x in Path(name).parts): errors.append(f'Private path: {name}')
  if p.suffix not in ALLOW and name not in SPECIAL: errors.append(f'Unexpected type: {name}')
  if p.suffix=='.json' and name not in JSON: errors.append(f'Unreviewed JSON: {name}')
  b=p.read_bytes()
  if len(b)>250000: errors.append(f'Oversized source: {name}')
  try: s=b.decode('utf-8')
  except UnicodeDecodeError: errors.append(f'Binary: {name}'); continue
  if SECRET.search(s): errors.append(f'Credential-like text: {name}')
  if chr(0) in s: errors.append(f'NUL: {name}')
 return errors
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--tracked',action='store_true');a=p.parse_args()
 if a.tracked: paths=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().strip(chr(0)).split(chr(0))
 else: paths=[l.split('  ',1)[1] for l in (ROOT/'MANIFEST.sha256').read_text().splitlines()]+['MANIFEST.sha256']
 errors=check(paths)
 if errors: raise SystemExit('\n'.join(errors))
 print(f'Public-tree guard passed: {len(paths)} files')
