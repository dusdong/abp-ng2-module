///<reference path="../../../../../../node_modules/abp-web-resources/Abp/Framework/scripts/abp.d.ts"/>

import { Injectable } from '@angular/core';

/** 读取全局 abp.multiTenancy 配置，不选择或切换租户。 */
@Injectable({
    providedIn: 'root'
})
export class AbpMultiTenancyService {

    /** 返回当前多租户开关。6.1.0 的 abp.js 初始值为 false，应用配置可覆盖。 */
    get isEnabled(): boolean {
        return abp.multiTenancy.isEnabled;
    }

}