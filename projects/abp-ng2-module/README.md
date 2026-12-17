# @du-abp/abp-ng2-module

`@du-abp/abp-ng2-module@13.1.0` 为经典 ASP.NET Boilerplate 应用提供 Angular 服务和 HTTP 拦截器。

[上游项目](https://github.com/aspnetboilerplate/abp-ng2-module)由 Halil İbrahim Kalkan 等开发。此分支由 [dusdong](https://github.com/dusdong/abp-ng2-module) 独立维护，问题请提交到[维护仓](https://github.com/dusdong/abp-ng2-module/issues)。保留上游 `13.0.0` 的经典导出和 MIT 许可，详见包内 LICENSE。

应用提供同版的 Angular common 和 core（peer 为 `^21.2.4 || ^22.0.0`）以及 RxJS `^7.8.2`。使用经典 `abp-web-resources 6.1.0` 时，将 `Abp/Framework/scripts/abp.d.ts` 加入 TypeScript 编译，并在应用启动前加载一次相同目录的 `abp.js`。

将这些提供者加入应用，确保只注册一份拦截器。

```ts
import { HTTP_INTERCEPTORS, provideHttpClient, withInterceptorsFromDi } from '@angular/common/http';
import { AbpHttpInterceptor } from '@du-abp/abp-ng2-module';

export const providers = [
  provideHttpClient(withInterceptorsFromDi()),
  { provide: HTTP_INTERCEPTORS, useClass: AbpHttpInterceptor, multi: true }
];
```
