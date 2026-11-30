import { MPKB } from '../../web/sdk.mjs';

export async function openKnowledge() {
  // The Python compiler emits the same four-node map in both themes.
  // Local preview lives under /web/; workers.dev production lives at /.
  const base = new URL(location.pathname.startsWith('/web/') ? '/web/' : '/', location.origin);
  const kb = new MPKB(base);
  const catalog = await kb.init();
  // The independent Deploy button template may have no account variable.
  const match = /^mpkb-web\.([a-z0-9-]+)\.workers\.dev$/.exec(base.hostname);
  if (match) {
    const map = await kb.load('storage-map.json');
    if (map.worker_names) {
      kb.bases = Object.fromEntries(Object.entries(map.worker_names).map(([key,name]) =>
        [key, new URL('https://' + name + '.' + match[1] + '.workers.dev/')]));
    }
  }
  return { kb, catalog };
}
