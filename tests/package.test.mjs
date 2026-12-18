import { strict as assert } from 'node:assert';
import { execFileSync } from 'node:child_process';
import { hash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { basename } from 'node:path';
import { test } from 'node:test';
import ts from 'typescript';
import '@angular/compiler';

const root = new URL('../', import.meta.url);
const project = new URL('projects/abp-ng2-module/', root);
const output = new URL('dist/abp-ng2-module/', root);
const installed = new URL('node_modules/@du-abp/abp-ng2-module/', root);
const manifest = JSON.parse(readFileSync(new URL('package.json', output), 'utf8'));
const entry = manifest.exports['.'];

test('开发根禁止发布，不提供发布脚本', () => {
  const workspace = JSON.parse(readFileSync(new URL('package.json', root), 'utf8'));
  assert.equal(workspace.private, true);
  assert.notEqual(workspace.name, manifest.name);
  for (const [script, command] of Object.entries(workspace.scripts)) {
    assert.doesNotMatch(script, /publish/i);
    assert.doesNotMatch(command, /\bpublish\b/);
  }
});

test('生产包保留作者，指向维护仓并声明发行身份与依赖', () => {
  assert.equal(manifest.name, '@du-abp/abp-ng2-module');
  assert.equal(manifest.description, '经典 ASP.NET Boilerplate 的 Angular 适配器（独立维护版）');
  assert.equal(manifest.private, undefined);
  const source = JSON.parse(readFileSync(new URL('package.json', project), 'utf8'));
  assert.equal(manifest.version, source.version);
  for (const pkg of [source, manifest]) {
    assert.deepEqual(pkg.publishConfig, {
      registry: 'https://registry.npmjs.org/',
      access: 'public',
      tag: 'latest'
    });
  }
  assert.equal(manifest.scripts, undefined);
  assert.deepEqual(manifest.author, { name: 'Halil İbrahim Kalkan', email: 'hi_kalkan@yahoo.com' });
  assert.equal(manifest.repository.url, 'git+https://github.com/dusdong/abp-ng2-module.git');
  assert.equal(manifest.bugs.url, 'https://github.com/dusdong/abp-ng2-module/issues');
  assert.deepEqual(manifest.dependencies, { tslib: '^2.8.1' });
  assert.deepEqual(manifest.peerDependencies, {
    '@angular/common': '^21.2.4 || ^22.0.0',
    '@angular/core': '^21.2.4 || ^22.0.0',
    rxjs: '^7.8.2'
  });
});

test('生产包内的许可和说明与库工程一致', () => {
  assert.equal(manifest.license, 'MIT');
  for (const path of ['LICENSE', 'README.md']) {
    assert.deepEqual(readFileSync(new URL(path, output)), readFileSync(new URL(path, project)));
  }
  // 上游 425ebf42e71910f9e9d5ef4c101910c6aab734c5:LICENSE。
  assert.equal(hash('sha256', readFileSync(new URL('LICENSE', output))),
    '7e6928049061b18f93b8d04e3de314853c654d289ead23fa2f53b0481e5adb32');
  const readme = readFileSync(new URL('README.md', output), 'utf8');
  assert.doesNotMatch(readme, /隔离|候选|待核实|仍需实包消费验证|已发布|已发行/);
  assert.ok(readme.includes(`${manifest.name}@${manifest.version}`));
  assert.match(readme, /github\.com\/aspnetboilerplate\/abp-ng2-module/);
  assert.ok(readme.includes(manifest.bugs.url));
});

test('归档仅含生产文件，逐件比对生产目录及供 Karma 使用的实包', () => {
  const tarball = process.env.ADAPTER_TGZ;
  assert.ok(tarball, '请按 README.MD 设置 ADAPTER_TGZ');
  assert.match(entry.default, /^\.\/fesm2022\/[\w.-]+\.mjs$/);
  assert.match(entry.types, /^\.\/types\/[\w.-]+\.d\.ts$/);
  assert.deepEqual(manifest.exports, {
    './package.json': { default: './package.json' },
    '.': { types: './' + manifest.typings, default: './' + manifest.module }
  });
  const files = ['LICENSE', 'README.md', 'package.json', manifest.typings, manifest.module, manifest.module + '.map'];
  const list = execFileSync('tar', ['-tzf', tarball], { encoding: 'utf8' }).trimEnd().split(/\r?\n/);
  assert.deepEqual(list.sort(), files.map(file => 'package/' + file).sort());
  for (const file of files) {
    const packed = execFileSync('tar', ['-xOzf', tarball, 'package/' + file]);
    assert.deepEqual(packed, readFileSync(new URL(file, output)), file);
    assert.deepEqual(packed, readFileSync(new URL(file, installed)), file);
  }
});

// 上游只有续期方法带 JSDoc。仅还原声明上的独立注释行，保留其余字节（包括空白）参与原摘要核对。
function restoreUpstreamDocs(text) {
  const file = ts.createSourceFile('adapter.d.ts', text, ts.ScriptTarget.Latest, true);
  const original = `    /**
     * Try to authenticate with refresh token and return if auth succeed
     */
`;
  let result = '';
  let offset = 0;
  let count = 0;
  for (const declaration of file.statements.filter(ts.isClassDeclaration)) {
    for (const node of [declaration, ...declaration.members]) {
      for (const doc of ts.getJSDocCommentsAndTags(node).filter(ts.isJSDoc)) {
        assert.match(doc.getText(file), /\p{Script=Han}/u, '公开声明缺少中文说明');
        const start = text.lastIndexOf('\n', doc.pos - 1) + 1;
        assert.equal(text.slice(start, doc.pos), node === declaration ? '' : '    ');
        assert.equal(text[doc.end], '\n');
        result += text.slice(offset, start);
        if (declaration.name.text === 'RefreshTokenService' && node.name?.text === 'tryAuthWithRefreshToken') {
          result += original;
        }
        offset = doc.end + 1;
        count++;
      }
    }
  }
  assert.equal(count, 49, '请核对公开声明的中文 JSDoc 覆盖范围');
  return result + text.slice(offset);
}

test('包根提供上游 13.0.0 的全部运行导出和相同的公开声明', async () => {
  assert.equal(import.meta.resolve(manifest.name), new URL(entry.default, installed).href);
  const api = await import(manifest.name);
  assert.deepEqual(Object.keys(api), [
    'AbpHttpConfigurationService', 'AbpHttpInterceptor', 'AbpModule', 'AbpMultiTenancyService',
    'AbpSessionService', 'AbpUserConfigurationService', 'FeatureCheckerService', 'LocalizationService',
    'LogService', 'MessageService', 'NotifyService', 'PermissionCheckerService', 'RefreshTokenService',
    'SettingService', 'TokenService', 'UtilsService'
  ]);
  // 对照 npm 上游原包 types/abp-ng2-module.d.ts，含三个仅类型导出。
  assert.equal(hash('sha256', restoreUpstreamDocs(readFileSync(new URL(entry.types, output), 'utf8'))),
    '53584fab86bf50a3b38e7ed840c89421b36c2da3395db5dfcc205c25cad29dde');
});

test('partial 模块引用配套映射，只嵌入生产源码及编译器生成的入口', () => {
  const js = readFileSync(new URL(entry.default, output), 'utf8');
  const map = JSON.parse(readFileSync(new URL(entry.default + '.map', output), 'utf8'));
  assert.match(js, /ɵɵngDeclareNgModule/);
  assert.equal(map.version, 3);
  assert.equal(map.file, basename(entry.default));
  assert.ok(js.trimEnd().endsWith('//# sourceMappingURL=' + map.file + '.map'));
  assert.ok(map.mappings.length > 0);
  assert.equal(map.sources.length, map.sourcesContent.length);
  const prefix = '../../../projects/abp-ng2-module/src/';
  assert.ok(map.sources.includes(prefix + 'lib/interceptors/abpHttpInterceptor.ts'));
  assert.ok(map.sources.includes(prefix + 'public-api.ts'));
  for (const [i, source] of map.sources.entries()) {
    assert.ok(source.startsWith(prefix), source);
    const name = source.slice(prefix.length);
    if (name === basename(map.file, '.mjs') + '.ts') {
      assert.match(map.sourcesContent[i], /Generated bundle index[\s\S]*export \* from '\.\/public-api';/);
    } else {
      assert.match(name, /^(?:public-api|lib\/(?:[\w-]+\/)*[\w.-]+)\.ts$/);
      assert.doesNotMatch(name, /\.spec\.ts$/);
      const original = readFileSync(new URL('src/' + name, project), 'utf8');
      assert.equal(map.sourcesContent[i], original.replace(/^\uFEFF/, ''), name);
    }
  }
});
