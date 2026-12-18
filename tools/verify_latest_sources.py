from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parents[1]
pins=json.loads((root/'tools/latest_source_pins.json').read_text())
for name,pin in pins.items():
 p=root/name
 if not p.is_file() or p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=pin: raise SystemExit('Source mismatch: '+name)
print(f'Authenticated {len(pins)} publication source files (110 original pins, one privacy-redacted historical document)')
