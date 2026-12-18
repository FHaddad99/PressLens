from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parents[1]
pins=json.loads((root/'tools/final_source_pins.json').read_text())
if len(pins)!=42: raise SystemExit('Unexpected source count')
for name,pin in pins.items():
 p=root/name
 if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=pin: raise SystemExit('Source mismatch: '+name)
print('Authenticated 42 final application source files')
