///<reference path="../../../../../node_modules/abp-web-resources/Abp/Framework/scripts/abp.d.ts"/>

import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';

declare var jQuery: any;
declare var abp: any;

/** 通过 HttpClient 获取用户配置，依赖全局 jQuery 和 abp。 */
@Injectable({
    providedIn: 'root'
})
export class AbpUserConfigurationService {

    constructor(private _http: HttpClient) {
        
    }

    /**
     * 订阅 /AbpUserConfiguration/GetAll，成功后将响应体的 JSON 副本深合并到全局 abp。
     * 调用立即返回，重复调用会再次请求。此入口不提供完成通知、取消句柄或错误处理。
     */
    initialize(): void {
        this._http.get('/AbpUserConfiguration/GetAll')
            .subscribe(result => {
                jQuery.extend(true, abp, JSON.parse(JSON.stringify(result)));
            });
    }

}