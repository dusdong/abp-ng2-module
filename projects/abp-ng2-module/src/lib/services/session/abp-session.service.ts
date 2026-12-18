///<reference path="../../../../../../node_modules/abp-web-resources/Abp/Framework/scripts/abp.d.ts"/>

import { Injectable } from '@angular/core';

/** 每次读取全局 abp.session。请先加载 abp.js 并等待会话配置就绪，标识缺失时可能为 undefined 或 null。 */
@Injectable({
    providedIn: 'root'
})
export class AbpSessionService {

    /** 当前会话用户标识，匿名时可能为空。 */
    get userId(): number | undefined {
        return abp.session.userId;
    }

    /** 当前会话租户标识，宿主侧可为空。此值来自会话配置，与选择租户的 Cookie 分开读取。 */
    get tenantId(): number | undefined {
        return abp.session.tenantId;
    }

    /** 发起模拟登录的用户标识，未模拟时可为空。 */
    get impersonatorUserId(): number | undefined {
        return abp.session.impersonatorUserId;
    }

    /** 发起模拟登录的用户所属租户标识，未模拟或从宿主侧发起时可为空。 */
    get impersonatorTenantId(): number | undefined {
        return abp.session.impersonatorTenantId;
    }

    /** 读取会话所属端。6.1.0 脚本新建会话对象时默认为 HOST，须结合加载后的配置判断。 */
    get multiTenancySide(): abp.multiTenancy.sides {
        return abp.session.multiTenancySide;
    }

}