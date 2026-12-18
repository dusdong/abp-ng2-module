///<reference path="../../../../../../node_modules/abp-web-resources/Abp/Framework/scripts/abp.d.ts"/>

import { Injectable } from '@angular/core';

/** 通过全局 abp.auth 检查客户端权限。应用负责加载和更新授权数据，服务端仍须独立鉴权。 */
@Injectable({
    providedIn: 'root'
})
export class PermissionCheckerService {

    /** 6.1.0 按权限名查 grantedPermissions，条目为 null 或 undefined 时返回 false，其他值均返回 true。 */
    isGranted(permissionName: string): boolean {
        return abp.auth.isGranted(permissionName);
    }

}