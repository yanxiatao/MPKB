#!/usr/bin/env python3
"""Generate four self-contained templates for official Deploy to Cloudflare buttons."""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = {'data': 'mpkb-data-00', 'index': 'mpkb-index-00', 'docs': 'mpkb-docs-00', 'web': 'mpkb-web'}
FILES = ['src/compiler.py', 'fixtures/demo.json', 'web/index.html', 'web/app.js', 'web/sdk.mjs', 'web/style.css', *('deploy/' + n + '.json' for n in NAMES)]
IGNORE = '/dist/\n__pycache__/\n*.pyc\nnode_modules/\n.wrangler/\n.env*\n.dev.vars*\n'


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    for role, name in NAMES.items():
        root = ROOT / 'one-click' / role
        root.mkdir(parents=True, exist_ok=True)
        for rel in FILES:
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dest)
        shutil.copyfile(ROOT / 'scripts/button_build.py', root / 'build.py')
        cfg = json.loads((ROOT / 'deploy' / (role + '.json')).read_text(encoding='utf-8'))
        cfg['assets']['directory'] = './dist/' + role
        write_json(root / 'wrangler.json', cfg)
        write_json(root / 'package.json', {'name': name, 'version': '0.1.0', 'private': True,
                   'scripts': {'build': 'python3 build.py', 'deploy': 'wrangler deploy', 'dev': 'wrangler dev'},
                   'devDependencies': {'wrangler': '^4.0.0'}})
        (root / '.gitignore').write_text(IGNORE, encoding='utf-8')
        (root / 'README.md').write_text(f'# {name}\n\nGenerated isolated MPKB demo Worker template. Do not rename the Worker.\n\n'
            'Keep all four Workers on the same Cloudflare account. Use Workers Free. '
            'Build: `npm run build`. Deploy: `npm run deploy`. No runtime Worker script.\n\n'
            'For custom domains or absolute LLM links, set the web build variable `CF_WORKERS_SUBDOMAIN` '
            'to the account workers.dev label, then rebuild. All data is synthetic.\n\n'
            'Source and four-node setup: https://github.com/yanxiatao/MPKB\n', encoding='utf-8')
        if role == 'web':
            site_files = ['rspress.config.ts', 'scripts/publish_site.py']
            site_files.extend(str(p.relative_to(ROOT)) for p in sorted((ROOT / 'site').rglob('*')) if p.is_file())
            for rel in site_files:
                dest = root / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / rel, dest)
            pkg = json.loads((ROOT / 'package.json').read_text(encoding='utf-8'))
            pkg['name'] = name
            pkg['scripts'] = {'build': 'python3 build.py && npm run site:build', 'site:build': pkg['scripts']['site:build'], 'deploy': 'wrangler deploy', 'dev': 'wrangler dev'}
            pkg['devDependencies'] = {'wrangler': '^4.0.0'}
            write_json(root / 'package.json', pkg)
            (root / '.gitignore').write_text(IGNORE + '/site-build/\n.rspress/\n', encoding='utf-8')
        print(name)


if __name__ == '__main__':
    main()
