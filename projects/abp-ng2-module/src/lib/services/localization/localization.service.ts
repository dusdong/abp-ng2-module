///<reference path="../../../../../../node_modules/abp-web-resources/Abp/Framework/scripts/abp.d.ts"/>

import { Injectable } from '@angular/core';

/** 访问全局 abp.localization。先加载 abp.js，再由应用填充语言和文本资源。 */
@Injectable({
    providedIn: 'root'
})
export class LocalizationService {

    /** 返回语言列表的原引用，6.1.0 初始为空数组。 */
    get languages(): abp.localization.ILanguageInfo[] {
        return abp.localization.languages;
    }

    /** 返回当前语言对象的原引用，6.1.0 初始为空对象。 */
    get currentLanguage(): abp.localization.ILanguageInfo {
        return abp.localization.currentLanguage;
    }

    /**
     * 按键查找文本，资源或键缺失时返回原键。
     * @param sourceName 资源名称，空串时使用全局默认源。
     */
    localize(key: string, sourceName: string): string {
        return abp.localization.localize(key, sourceName);
    }
    
    /** 返回绑定资源的查询函数，首个参数为键，后续参数用于格式化。每次调用时读取文本。 */
    getSource(sourceName: string): (...key: string[]) => string {
        return abp.localization.getSource(sourceName);
    }

}