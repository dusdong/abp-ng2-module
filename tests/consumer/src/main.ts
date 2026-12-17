import { Component, importProvidersFrom, inject } from '@angular/core';
import { HTTP_INTERCEPTORS, provideHttpClient, withInterceptorsFromDi } from '@angular/common/http';
import { bootstrapApplication } from '@angular/platform-browser';
import { AbpModule, AbpHttpInterceptor, TokenService } from '@du-abp/abp-ng2-module';

@Component({selector: 'app-root', template: 'ABP', standalone: true})
class App { readonly tokens = inject(TokenService); }

bootstrapApplication(App, {providers: [
  importProvidersFrom(AbpModule),
  provideHttpClient(withInterceptorsFromDi()),
  {provide: HTTP_INTERCEPTORS, useClass: AbpHttpInterceptor, multi: true}
]});
