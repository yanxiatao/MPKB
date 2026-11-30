#!/usr/bin/env python3
"""Merge only Rspress frontend assets into the compiler's existing web node."""
import shutil
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.compiler import validate

def main():
    out = ROOT / 'dist'
    web = out / 'web'
    built = ROOT / 'site-build'
    for name in ('index.html','search.html','llms.txt','llms-full.txt'):
        if not (built / name).is_file():
            raise SystemExit('Missing Rspress output: ' + name)
    old_llms = (web / 'llms.txt').read_text(encoding='utf-8')
    protected = {'catalog.json','storage-map.json','sdk.mjs','_headers','health.json','robots.txt','packs'}
    for name in protected:
        if (built / name).exists():
            raise SystemExit('Rspress collides with MPKB asset: ' + name)
    shutil.copytree(built, web, dirs_exist_ok=True)
    with (web / 'llms.txt').open('a', encoding='utf-8') as f:
        f.write('\n\n## Versioned MPKB knowledge\n\n' + old_llms)
    # Retain the standalone SDK and static data; the old handwritten UI is not published.
    for name in ('app.js','style.css'):
        (web / name).unlink(missing_ok=True)
    validate(out)
    print('Rspress Default merged into ' + str(web))

if __name__ == '__main__':
    main()
