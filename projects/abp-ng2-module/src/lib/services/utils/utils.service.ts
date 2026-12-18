///<reference path="../../../../../../node_modules/abp-web-resources/Abp/Framework/scripts/abp.d.ts"/>

import {Injectable} from '@angular/core';

/** 委托全局 abp.utils 操作当前文档可访问的 Cookie。 */
@Injectable({
  providedIn: 'root'
})
export class UtilsService {
  /** 读取首个匹配键的解码值。6.1.0 中缺失时实际返回 null，空值返回空串。 */
  getCookieValue(key: string): string {
    return abp.utils.getCookieValue(key);
  }

  /** 写入 Cookie。省略到期时间时按会话保存，省略路径或域时由浏览器采用默认作用域。 */
  setCookieValue(key: string, value: string, expireDate?: Date, path?: string, domain?: string, attributes?: any): void {
    abp.utils.setCookieValue(key, value, expireDate, path, domain, attributes);
  }

  /** 按指定路径写过期 Cookie。6.1.0 不传 Domain，不能保证清除其他作用域的同名项。 */
  deleteCookie(key: string, path?: string): void {
    abp.utils.deleteCookie(key, path);
  }
}
