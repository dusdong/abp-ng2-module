import { TestBed } from '@angular/core/testing';
import {
    HTTP_INTERCEPTORS, HttpClient, HttpErrorResponse, provideHttpClient, withInterceptorsFromDi
} from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { AbpHttpInterceptor, RefreshTokenService } from '@du-abp/abp-ng2-module';
import { lastValueFrom, materialize, NEVER, Observable, of, throwError, timeout, TimeoutError, toArray } from 'rxjs';

// 在请求通知已收齐后断言。超时发生在 materialize 之外，不能作为请求错误通过。
function observe(stream: Observable<unknown>, deadline = 2000) {
    return lastValueFrom(stream.pipe(materialize(), toArray(), timeout(deadline)));
}

describe('生产归档中的 AbpHttpInterceptor', () => {
    const url = '/api/sample';
    const businessError = { __abp: true, success: false, error: { message: 'sample' } };
    const previous = (window as any).abp;
    let backend: HttpTestingController;
    let refresh: jasmine.Spy;
    let showError: jasmine.Spy;

    function start(refreshResult?: Observable<boolean>, blob = false) {
        refresh = jasmine.createSpy('tryAuthWithRefreshToken').and.returnValue(refreshResult);
        showError = jasmine.createSpy('message.error');
        (window as any).abp = {
            auth: { getToken: () => refresh.calls.any() ? 'renewed' : 'initial' },
            utils: { getCookieValue: (key: string) => ({
                'Abp.Localization.CultureName': 'zh-CN',
                'Abp.TenantId': '42'
            })[key] },
            multiTenancy: { tenantIdCookieName: 'Abp.TenantId' },
            message: { error: showError },
            log: { error: jasmine.createSpy('log.error') }
        };
        TestBed.configureTestingModule({
            providers: [
                provideHttpClient(withInterceptorsFromDi()),
                provideHttpClientTesting(),
                { provide: HTTP_INTERCEPTORS, useClass: AbpHttpInterceptor, multi: true },
                ...(refreshResult ? [{
                    provide: RefreshTokenService, useValue: { tryAuthWithRefreshToken: refresh }
                }] : [])
            ]
        });
        backend = TestBed.inject(HttpTestingController);
        const client = TestBed.inject(HttpClient);
        return observe(blob ? client.get(url, { responseType: 'blob' }) : client.get(url));
    }

    function request(token = 'initial') {
        const test = backend.expectOne({ method: 'GET', url });
        const headers = test.request.headers;
        expect(headers.get('Abp.TenantId')).toBe('42');
        expect(headers.get('.AspNetCore.Culture')).toBe('zh-CN');
        expect(headers.get('Accept-Language')).toBe('zh-CN');
        expect(headers.get('Authorization')).toBe('Bearer ' + token);
        return test;
    }

    afterEach(() => {
        (window as any).abp = previous;
        backend.verify();
    });

    async function expectFailure(result: ReturnType<typeof observe>, status: number, body: unknown) {
        const events = await result;
        expect(events.map(event => event.kind)).toEqual(['E']);
        const error = events[0].error;
        expect(error).toBeInstanceOf(HttpErrorResponse);
        expect(error.status).toBe(status);
        expect(error.error).toBe(body);
    }

    it('返回正常响应并完成', async () => {
        const result = start();
        request().flush({ value: 1 });
        const events = await result;
        expect(events.map(event => event.kind)).toEqual(['N', 'C']);
        expect(events[0].value).toEqual({ value: 1 });
        expect(refresh).not.toHaveBeenCalled();
    });

    it('原样交付普通业务错误', async () => {
        const result = start();
        request().flush(businessError, { status: 400, statusText: 'Bad Request' });
        await expectFailure(result, 400, businessError);
        expect(refresh).not.toHaveBeenCalled();
    });

    it('解析并展示 JSON Blob 业务错误，同时交付原始 Blob', async () => {
        const result = start(undefined, true);
        const body = new Blob([JSON.stringify(businessError)], { type: 'application/json' });
        request().flush(body, {
            status: 400, statusText: 'Bad Request', headers: { 'Content-Type': body.type }
        });
        await expectFailure(result, 400, body);
        expect(showError).toHaveBeenCalledOnceWith('sample', undefined, undefined);
        expect(refresh).not.toHaveBeenCalled();
    });

    const unauthorized = { status: 401, statusText: 'Unauthorized' };

    it('未提供续期服务时交付原 401', async () => {
        const result = start();
        request().flush(businessError, unauthorized);
        await expectFailure(result, 401, businessError);
        expect(refresh).not.toHaveBeenCalled();
    });

    it('续期成功后用新凭据重发一次并完成', async () => {
        const result = start(of(true));
        request().flush(businessError, unauthorized);
        request('renewed').flush({ value: 2 });
        const events = await result;
        expect(events.map(event => event.kind)).toEqual(['N', 'C']);
        expect(events[0].value).toEqual({ value: 2 });
        expect(refresh).toHaveBeenCalledTimes(1);
    });

    it('续期返回 false 时交付原 401 且不重发', async () => {
        const result = start(of(false));
        request().flush(businessError, unauthorized);
        await expectFailure(result, 401, businessError);
        expect(refresh).toHaveBeenCalledTimes(1);
    });

    it('续期报错时交付该错误且不重发', async () => {
        const failure = new Error('refresh');
        const result = start(throwError(() => failure));
        request().flush(businessError, unauthorized);
        const events = await result;
        expect(events.map(event => event.kind)).toEqual(['E']);
        expect(events[0].error).toBe(failure);
        expect(refresh).toHaveBeenCalledTimes(1);
    });
});

it('永不终止的订阅按超时失败，不产生请求错误记录', async () => {
    await expectAsync(observe(NEVER, 10)).toBeRejectedWithError(TimeoutError);
});
