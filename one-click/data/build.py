#!/usr/bin/env python3
"""Build an isolated, assets-only Deploy-to-Cloudflare application."""
import json
import os
import re
from pathlib import Path
from src.compiler import build, write_json

ROOT = Path(__file__).resolve().parent
NAMES = {'web': 'mpkb-web', 'data': 'mpkb-data-00', 'index': 'mpkb-index-00', 'docs': 'mpkb-docs-00'}


def main():
    cfg = json.loads((ROOT / 'wrangler.json').read_text(encoding='utf-8'))
    role = next((k for k, v in NAMES.items() if v == cfg.get('name')), None)
    if role is None:
        raise SystemExit('Keep the default Worker name so the four nodes can find each other.')
    expected = {'directory': './dist/' + role, 'run_worker_first': False,
                'html_handling': 'auto-trailing-slash' if role in ('web', 'docs') else 'none',
                'not_found_handling': 'none'}
    if set(cfg) != {'name', 'compatibility_date', 'workers_dev', 'assets'} or cfg['workers_dev'] is not True or cfg['assets'] != expected:
        raise SystemExit('Invalid assets-only deploy configuration')
    subdomain = os.environ.get('CF_WORKERS_SUBDOMAIN', '').strip()
    if subdomain and not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]*[a-z0-9])?', subdomain):
        raise SystemExit('CF_WORKERS_SUBDOMAIN must be the account subdomain only, not a URL')
    out = ROOT / 'dist'
    build(ROOT / 'fixtures/demo.json', out, subdomain)
    if role == 'web' and not subdomain:
        # No credentials or Cloudflare API calls are needed. Browser derives the
        # account label from the public production workers.dev URL.
        web = out / 'web'
        mapping = json.loads((web / 'storage-map.json').read_text(encoding='utf-8'))
        mapping['worker_names'] = NAMES
        write_json(web / 'storage-map.json', mapping)
        source = (web / 'sdk.mjs').read_text(encoding='utf-8')
        old = 'this.catalog=catalog;this.bases=Object.fromEntries(Object.entries(map.bases).map(([k,v])=>[k,new URL(v,this.webBase)]));return catalog;'
        new = '''this.catalog=catalog;
    const match=/^mpkb-web\\.([a-z0-9-]+)\\.workers\\.dev$/.exec(this.webBase.hostname);
    const bases=map.worker_names&&match?Object.fromEntries(Object.entries(map.worker_names).map(([k,v])=>[k,`https://${v}.${match[1]}.workers.dev/`])):map.bases;
    this.bases=Object.fromEntries(Object.entries(bases).map(([k,v])=>[k,new URL(v,this.webBase)]));return catalog;'''
        if source.count(old) != 1:
            raise SystemExit('SDK template changed: update deployment adapter')
        (web / 'sdk.mjs').write_text(source.replace(old, new), encoding='utf-8')
        (web / 'llms.txt').write_text(
            '# MPKB Preview\n\n> Synthetic demonstration data, not real E6E knowledge.\n\n'
            'Use the companion static docs Worker at '
            'https://mpkb-docs-00.ACCOUNT.workers.dev/llms.txt . '
            'Replace ACCOUNT with the same account subdomain in this page\'s production URL '
            '(https://mpkb-web.ACCOUNT.workers.dev/llms.txt). '
            'The docs Worker has directly readable HTML and a relative-link index.\n', encoding='utf-8')
    print('Assets ready: ' + str(out / role))


if __name__ == '__main__':
    main()
