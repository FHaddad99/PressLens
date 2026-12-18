from pathlib import Path
import hashlib
root=Path(__file__).resolve().parents[1]
seen=set()
for line in (root/'MANIFEST.sha256').read_text().splitlines():
 h,n=line.split('  ',1); p=root/n
 if n in seen or not p.resolve().is_relative_to(root) or p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=h: raise SystemExit('Manifest mismatch: '+n)
 seen.add(n)
print(f'Authenticated {len(seen)} payloads')
