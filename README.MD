# 经典 ASP.NET Boilerplate Angular 适配器

本仓由 [dusdong](https://github.com/dusdong/abp-ng2-module) 独立维护，问题请提交到[维护仓](https://github.com/dusdong/abp-ng2-module/issues)。上游为 [aspnetboilerplate/abp-ng2-module](https://github.com/aspnetboilerplate/abp-ng2-module)，原作者 Halil İbrahim Kalkan。生产库沿用 MIT，已从上游[初始提交](https://github.com/aspnetboilerplate/abp-ng2-module/blob/425ebf42e71910f9e9d5ef4c101910c6aab734c5/LICENSE)恢复[完整许可](projects/abp-ng2-module/LICENSE)。

正式包名为 **`@du-abp/abp-ng2-module`**，已在 npmjs 公开[首发版 13.1.0](https://www.npmjs.com/package/@du-abp/abp-ng2-module/v/13.1.0)。后续版须从登记的公开提交制包并独立验收。[生产库说明](projects/abp-ng2-module/README.md)给出全局资源要求及拦截器注册方式。[制包边界](PUBLISH.MD)说明哪些输入可用于验收。

## 维护与交付

公开仓 `dusdong/abp-ng2-module` 负责适配器的导出、声明、peer 依赖、服务与拦截器回归。集成分支为 `master`，任务使用 `codex/<任务>`。发行仓以 `abp-ng2-module` 的 gitlink 固定源码提交。核对登记源与提交后在具名分支工作，固定版本也不使用分离 HEAD 验收。

组件维护者按原锁构建并验证实包。发行维护者用同一归档在下列三组 Angular 版本分别验证正式包名、旧名精确别名和单实例，再单独审批 npm 发布。回归时暂停切换，在独立具名分支恢复上次已验提交、对应包和锁，重验拦截器及真实请求，不覆盖已发布版本。

## 身份和兼容性

- 以 [npm 上游 13.0.0](https://registry.npmjs.org/abp-ng2-module/13.0.0) 为基线，保留 16 个运行时导出、3 个仅类型导出和 `tslib ^2.8.1`。上游只声明 Angular 21。维护版的 common、core peer 为 `^21.2.4 || ^22.0.0`，直接使用的 RxJS 由应用提供，peer 为 `^7.8.2`。
- 使用原锁的 Angular 21.2.4、TypeScript 5.9.3、ng-packagr 21.2.0 生产 partial 库。保留 ng-packagr 从 scoped 包名生成文件名的默认行为。按 `exports["."]` 查找 JS 和声明，避免硬编码内部文件路径。
- 组件运行测试使用 Angular 21.2.4 和 RxJS 7.8.2。下方两个独立应用夹具用于编译检查。Angular 21.2.4、22.0.0、22.3.3 的完整应用兼容结论需分别以同一归档的实测为准。

## 从干净副本制包与回归

使用 Python 3.11+、Git、Node.js 24.22.3、Yarn Classic 1.22.22、npm 11.21.2、tar 和 Chrome。在组件仓干净检出根目录运行。请先将 `CHROME_BIN` 设为 Chrome 可执行文件绝对路径。Karma 仅监听动态回环端口。

```sh
set -e
python3 -B -m unittest discover -s tests -p 'test_npm*.py' -v
work="$(mktemp -d)/component"
python3 -B scripts/npm_check.py "$work"
```

[独立 CI](.github/workflows/npm-ci.yml) 对 master 推送和目标为 master 的 PR 运行同一检查。PR 记录来源和合并检出，CI 无发布权限，产物不进入发行流程。脚本比对 Git 锁与生产清单，冻结安装后运行 Karma 和 production partial 构建，在 `dist/abp-ng2-module` 上仅执行一次 `npm pack --ignore-scripts`，再以该归档为 `ADAPTER_TGZ` 核对实包、类型与拦截器。仅使用新目录，成功时 `$work/tarballs` 中有一个 tgz 及绑定其 SHA-256 的 `component.json`。默认使用独立空缓存。本地已有可信的独立原锁缓存时，可设置 `YARN_CACHE_FOLDER` 并以 `YARN_OFFLINE=1` 离线单并发安装。

包检查逐件比对归档、生产输出和解包目录，检查声明中的 49 段中文 JSDoc。测试仅在内存中将 TypeScript 识别的类和成员注释行还原为上游版本，再与上游 tarball 中 `types/abp-ng2-module.d.ts` 的原始 SHA-256 比对。其余字节须完全一致。第二次 Karma 仅从包根导入拦截器，使用 Angular 测试后端和模拟的全局 `abp`，检查租户、语言、正常响应、普通及 Blob 错误、单次 401 在无服务、续期成功、返回 false 和报错时的请求次数与终态。超时会单独失败。此处未覆盖并发续期、跨轮恢复、真实资源运行和后端联调。

## 独立应用编译夹具

沿用同一终端中的 `work` 和归档。脚本只在临时副本中按本次文件名生成 `file:` 依赖，保留原始夹具。首次执行从空目录生成消费锁，保留各自的锁及归档。复验同一组合时从各自应用目录的 `npm ci` 步骤开始。

```sh
check_adapter_consumer() (
  set -e
  cd "$work/app$1"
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
