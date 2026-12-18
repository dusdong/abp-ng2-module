///<reference path="../../../../../../node_modules/abp-web-resources/Abp/Framework/scripts/abp.d.ts"/>

import { Injectable } from '@angular/core';

/** 委托全局 abp.auth 管理凭据。6.1.0 按 abp.appPath 和 abp.domain 写 Cookie，清空操作不注销服务端会话。 */
@Injectable({
    providedIn: 'root'
})
export class TokenService {

    /** 读取访问凭据。6.1.0 中缺少 Cookie 时实际返回 null，读到空值时返回空串。 */
    getToken(): string {
        return abp.auth.getToken();
    }

    /** 读取访问凭据的 Cookie 名，默认 Abp.AuthToken。 */
    getTokenCookieName(): string {
        return abp.auth.tokenCookieName;
    }

    /** 在当前配置的作用域写空访问凭据。退出时须另行清空刷新凭据。 */
    clearToken(): void {
        abp.auth.clearToken();
    }

    /**
     * 写入访问凭据。
     * @param expireDate 绝对到期时间，省略时写会话 Cookie。
     */
    setToken(authToken: string, expireDate?: Date): void {
        abp.auth.setToken(authToken, expireDate);
    }

    /** 读取刷新凭据。6.1.0 中缺少 Cookie 时实际返回 null，读到空值时返回空串。 */
    getRefreshToken(): string {
        return abp.auth.getRefreshToken();
    }

    /** 读取刷新凭据的 Cookie 名，默认 Abp.AuthRefreshToken。 */
    getRefreshTokenCookieName(): string {
        return abp.auth.refreshTokenCookieName;
    }

    /** 在当前配置的作用域写空刷新凭据，保留访问凭据。 */
    clearRefreshToken(): void {
        abp.auth.clearRefreshToken();
    }

    /**
     * 写入刷新凭据。
     * @param expireDate 绝对到期时间，省略时写会话 Cookie。
     */
    setRefreshToken(refreshToken: string, expireDate?: Date): void {
        abp.auth.setRefreshToken(refreshToken, expireDate);
    }
}