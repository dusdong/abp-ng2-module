import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';

/** 供应用按需提供的续期服务。AbpHttpInterceptor 在收到 401 后从注入器查找实现。 */
@Injectable()
export abstract class RefreshTokenService {
    /**
     * 尝试续期。实现应在更新凭据后发出一次 true，拒绝时发出一次 false，然后完成。
     * @returns true 触发重发，false 交由拦截器处理原 401。流报错时发起者收到续期错误。
     */
    abstract tryAuthWithRefreshToken(): Observable<boolean>;
}