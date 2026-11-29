#!/usr/bin/env python3
# Checks a deployed copy of the wallet against this folder: every site file is downloaded (bypassing caches)
# and its SHA-256 compared; also build.txt's version, the .wasm Content-Type and caching headers.
#   python3 tools/check-site.py [https://web.bytecoin.community] [folder, default: the repository root]
# Exit code 1 if any site file differs or is missing. Header remarks are warnings only.
import hashlib, pathlib, sys, urllib.request

root = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else pathlib.Path(__file__).resolve().parent.parent)
base = (sys.argv[1] if len(sys.argv) > 1 else 'https://web.bytecoin.community').rstrip('/') + '/'
# not part of the site (the same list as the site ZIP)
SKIP_DIRS = {'build', 'tools', 'docs', '.git', '.github'}
SKIP_FILES = {'_headers', '.nojekyll', '.htaccess', '.gitignore', '.gitattributes'}

def site_files():
    for p in sorted(root.rglob('*')):
        rel = p.relative_to(root)
        if p.is_file() and rel.parts[0] not in SKIP_DIRS and p.name not in SKIP_FILES and not p.name.startswith('README'):
            yield rel.as_posix()

def get(path):
    req = urllib.request.Request(base + path, headers={'Cache-Control': 'no-cache', 'Pragma': 'no-cache',
                                                       'User-Agent': 'aww-check-site'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(), r.headers

bad, notes = 0, {}  # header remark -> files
for path in site_files():
    local = hashlib.sha256((root / path).read_bytes()).hexdigest()
    try:
        body, headers = get(path)
    except Exception as e:  # 404, TLS, timeout
        print(f'MISSING  {path}  ({e})')
        bad += 1
        continue
    remote = hashlib.sha256(body).hexdigest()
    if remote != local:
        print(f'DIFF     {path}  site {remote[:16]}…  here {local[:16]}…')
        bad += 1
    else:
        print(f'ok       {path}')
    cc = headers.get('Cache-Control', '')
    if path.endswith(('.html', '.js', '.wasm', '.txt', '.webmanifest')) and 'no-cache' not in cc and 'no-store' not in cc:
        notes.setdefault(f'Cache-Control "{cc}" (no-cache expected; the service worker revalidates anyway)', []).append(path)
    if path.endswith('.wasm') and headers.get_content_type() != 'application/wasm':
        notes.setdefault(f'Content-Type {headers.get_content_type()} (application/wasm expected; slower start)', []).append(path)

local_ver = next((l for l in (root / 'build.txt').read_text().splitlines() if l.startswith('version=')), '?')
try:
    site_ver = next((l for l in get('build.txt')[0].decode().splitlines() if l.startswith('version=')), '?')
except Exception:
    site_ver = 'none'
print(f'\nbuild.txt: site {site_ver}, here {local_ver}')
for note, paths in notes.items():
    print(f'note: {note}: {len(paths)} file(s): {", ".join(paths)}')
print(f'{bad} file(s) differ or missing' if bad else 'all site files identical')
sys.exit(1 if bad else 0)
