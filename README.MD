# 经典 ASP.NET Boilerplate Angular 适配器

本仓由 [dusdong](https://github.com/dusdong/abp-ng2-module) 独立维护，问题请提交到[维护仓](https://github.com/dusdong/abp-ng2-module/issues)。上游为 [aspnetboilerplate/abp-ng2-module](https://github.com/aspnetboilerplate/abp-ng2-module)，原作者 Halil İbrahim Kalkan。生产库沿用 MIT，已从上游[初始提交](https://github.com/aspnetboilerplate/abp-ng2-module/blob/425ebf42e71910f9e9d5ef4c101910c6aab734c5/LICENSE)恢复[完整许可](projects/abp-ng2-module/LICENSE)。

正式包名为 **`@du-abp/abp-ng2-module`**，首发目标为 `13.1.0`（npmjs、public、latest）。固定公开提交和发行仓 gitlink 后须重新制包并完成验收。[生产库说明](projects/abp-ng2-module/README.md)给出全局资源要求及拦截器注册方式。[制包边界](PUBLISH.MD)说明哪些输入可用于验收。

## 身份和兼容性

- 以 [npm 上游 13.0.0](https://registry.npmjs.org/abp-ng2-module/13.0.0) 为基线，保留 16 个运行时导出、3 个仅类型导出和 `tslib ^2.8.1`。上游只声明 Angular 21。维护版的 common、core peer 为 `^21.2.4 || ^22.0.0`，直接使用的 RxJS 由应用提供，peer 为 `^7.8.2`。
- 使用原锁的 Angular 21.2.4、TypeScript 5.9.3、ng-packagr 21.2.0 生产 partial 库。保留 ng-packagr 从 scoped 包名生成文件名的默认行为。按 `exports["."]` 查找 JS 和声明，避免硬编码内部文件路径。
- 组件运行测试使用 Angular 21.2.4 和 RxJS 7.8.2。下方两个独立应用夹具用于编译检查。Angular 21.2.4、22.0.0、22.3.3 的完整应用兼容结论需分别以同一归档的实测为准。

## 从干净副本制包与回归

在干净副本根目录使用 Node.js 24.22.3、Yarn Classic 1.22.22、npm 11.21.2、tar 和 Chrome。以下步骤将自产归档解到独立副本的空包目录，保持原锁及原依赖不变。已存在同名目录时请换用新副本。只对可信的本地构建输出执行解包。

```sh
set -e
yarn install --frozen-lockfile --non-interactive
node_modules/.bin/ng test abp-ng2-module --watch=false --browsers=ChromeHeadless
node_modules/.bin/ng build abp-ng2-module --configuration production
work=$(mktemp -d)
mkdir "$work/tarballs"
npm pack ./dist/abp-ng2-module --ignore-scripts --pack-destination "$work/tarballs"
export ADAPTER_TGZ="$work/tarballs/du-abp-abp-ng2-module-13.1.0.tgz"
shasum -a 256 "$ADAPTER_TGZ"

mkdir -p node_modules/@du-abp
mkdir node_modules/@du-abp/abp-ng2-module
tar -xzf "$ADAPTER_TGZ" --strip-components=1 -C node_modules/@du-abp/abp-ng2-module
node --test tests/package.test.mjs
node_modules/.bin/tsc -p projects/abp-ng2-module/tsconfig.package.json --noEmit
node_modules/.bin/ng test abp-ng2-module --watch=false --browsers=ChromeHeadless \
  --include=abp-http-interceptor.package.ts --ts-config=projects/abp-ng2-module/tsconfig.package.json
```

包检查逐件比对归档、生产输出和解包目录，核对声明与上游 tarball 中 `types/abp-ng2-module.d.ts` 的 SHA-256。第二次 Karma 仅从包根导入拦截器，使用 Angular 测试后端和模拟的全局 `abp`，检查租户、语言、正常响应、普通及 Blob 错误、单次 401 在无服务、续期成功、返回 false 和报错时的请求次数与终态。超时会单独失败。此处未覆盖并发续期、跨轮恢复、真实资源运行和后端联调。

## 独立应用编译夹具

沿用同一终端中的 `work` 和归档。首次执行从空目录生成消费锁，保留各自的锁及归档。复验同一组合时从各自应用目录的 `npm ci` 步骤开始。

```sh
check_adapter_consumer() (
  set -e
  cp -R tests/consumer "$work/app$1"
  cd "$work/app$1"
  cp "package-$1.json" package.json
  npm install --package-lock-only --ignore-scripts --strict-peer-deps
  npm ci --strict-peer-deps
  npm ls @du-abp/abp-ng2-module @angular/common @angular/core rxjs abp-web-resources
  node_modules/.bin/tsc -p tsconfig.json --noEmit
  node_modules/.bin/ng build sample --configuration production
)
check_adapter_consumer 21
check_adapter_consumer 22
```

检查消费锁的 `file:` 来源及完整性，核对实装文件与归档一致。按实装 `package.json` 的 `exports["."].default` 找到 FESM。在 21.2.4 的 `dist/stats.json` 和 22.3.3 的 `dist/browser-stats.json` 中核对浏览器 JS 的 `outputs`，确认 `inputs` 中该文件的 `bytesInOutput` 大于零。

22.3.3 夹具在 `@oxc-parser/binding-wasm32-wasi@0.158.0` 下将 `@emnapi/core` 和 `@emnapi/runtime` 固定为 `2.0.0-beta.3`。原来的 `2.0.0-alpha.6` 不满足 `@napi-rs/wasm-runtime@1.2.7` 的 peer。此覆盖仅用于该夹具，适配器和 Angular 的 peer 均按清单原样检查。
