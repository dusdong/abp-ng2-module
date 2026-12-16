import { strict as assert } from 'node:assert';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const output = new URL('../dist/abp-ng2-module/', import.meta.url);
const manifest = JSON.parse(readFileSync(new URL('package.json', output), 'utf8'));

test('生产包保留经典包名、运行依赖和 Angular 21、22 的 peer 范围', () => {
  assert.equal(manifest.name, 'abp-ng2-module');
  assert.deepEqual(manifest.dependencies, { tslib: '^2.8.1' });
  assert.deepEqual(manifest.peerDependencies, {
    '@angular/common': '^21.0.0 || ^22.0.0',
    '@angular/core': '^21.0.0 || ^22.0.0',
  });
});

test('包根提供经典类型和可由消费应用链接的 partial 模块', () => {
  const entry = manifest.exports['.'];
  const declarations = readFileSync(new URL(entry.types, output), 'utf8');
  const module = readFileSync(new URL(entry.default, output), 'utf8');
  for (const name of ['AbpModule', 'AbpHttpInterceptor', 'TokenService']) {
    assert.match(declarations, new RegExp(`\\b${name}\\b`));
  }
  assert.match(module, /ɵɵngDeclareNgModule/);
});
