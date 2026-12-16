# Important

Issues of this repository are tracked on https://github.com/aspnetboilerplate/aspnetboilerplate. Please create your issues on https://github.com/aspnetboilerplate/aspnetboilerplate/issues.

# abp-ng2-module

## Angular 21 和 22 本地候选

使用 Node.js 24.22.3、Yarn Classic 1.22.22 和 npm 11.21.2。在包含本次 peer 变更的干净副本根目录执行以下命令。库继续按原锁以 Angular 21 构建，两个应用分别链接同一份 partial 输出。

```sh
yarn install --frozen-lockfile --non-interactive
node_modules/.bin/ng test abp-ng2-module --watch=false --browsers=ChromeHeadless
node_modules/.bin/ng build abp-ng2-module --configuration production
node --test tests/package.test.mjs
work=$(mktemp -d)
mkdir "$work/tarballs"
npm pack ./dist/abp-ng2-module --ignore-scripts --pack-destination "$work/tarballs"
shasum -a 256 "$work/tarballs/abp-ng2-module-13.0.0.tgz"
```

在同一终端按以下方式运行两次编译验收。每次从空目录生成消费锁，复验同一组合时保留各自的锁和归档，直接从 `npm ci` 开始。保留 `file:` 来源和归档摘要，防止从公共注册表取得同名同版的其他内容。

```sh
check_adapter_consumer() (
  set -e
  cp -R tests/consumer "$work/app$1"
  cd "$work/app$1"
  cp "package-$1.json" package.json
  npm install --package-lock-only --ignore-scripts --strict-peer-deps
  npm ci --strict-peer-deps
  npm ls abp-ng2-module @angular/common @angular/core
  node_modules/.bin/tsc -p tsconfig.json --noEmit
  node_modules/.bin/ng build sample --configuration production
)
check_adapter_consumer 21
check_adapter_consumer 22
```

Angular 22 夹具在 `@oxc-parser/binding-wasm32-wasi@0.158.0` 下将 `@emnapi/core` 和 `@emnapi/runtime` 固定为 `2.0.0-beta.3`。原来的 `2.0.0-alpha.6` 不满足 `@napi-rs/wasm-runtime@1.2.7` 的 peer，导致 npm 严格解算失败。该设置仅用于这份测试工具链，适配器及 Angular 的 peer 均按清单原样检查。

核对实装文件与归档一致，并检查 Angular 21 的 `dist/stats.json` 和 Angular 22 的 `dist/browser-stats.json` 中浏览器 JS 对应的 `outputs` 条目。其 `inputs` 下的 `node_modules/abp-ng2-module/fesm2022/abp-ng2-module.mjs` 应有正数 `bytesInOutput`。此夹具只验证编译，接入应用时仍需加载经典全局脚本并完成运行验证。

## Installation

从公共注册表安装上游包时，按其实际 peer 范围选择 Angular 版本。

```bash
$ npm install abp-ng2-module --save
```
## Development

To generate all `*.js`, `*.js.map` and `*.d.ts` files:

```bash
$ ng build abp-ng2-module --configuration=production
```

## AbpHttpInterceptor

In order to use AbpHttpInterceptor in your module, first import it and AbpHttpInterceptor into your module like below;

```ts
import { AbpModule, AbpHttpInterceptor } from 'abp-ng2-module';
import { HTTP_INTERCEPTORS } from '@angular/common/http';
```

then, add it to your module providers like below;

```ts
imports: [
    ///other imports
],
providers: [
    ///other providers
    { provide: HTTP_INTERCEPTORS, useClass: AbpHttpInterceptor, multi: true }
]
```

## License

MIT