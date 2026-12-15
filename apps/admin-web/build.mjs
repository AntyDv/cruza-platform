import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { Script } from 'node:vm';
const page = readFileSync('index.html', 'utf8');
const admin = readFileSync('admin.js', 'utf8');
const bundle = page.replace(
  '<script src="/api/v1/dashboard/admin.js" defer></script>',
  () => '<script>' + admin + '</script>',
);
const scripts = [...bundle.matchAll(/<script>([\s\S]*?)<\/script>/g)];
if (scripts.length !== 2) throw Error('Falta un módulo del panel');
new Script(scripts.map((m) => m[1]).join('\n'));
mkdirSync('dist', { recursive: true });
writeFileSync('dist/index.html', bundle);
