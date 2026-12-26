export const choices = {
  role: {
    title: "最近一个项目里，你主要负责什么？",
    note: "选最接近的一项。",
    items: [
      ["field","安装调试与售后"],["product","产品设计与研发"],["integrator","方案设计与系统集成"],
      ["sales","渠道销售与售前"],["owner","公司经营或业务负责人"],["buyer","采购、招标与验收"],["learn","暂时在了解这个行业"]
    ]
  },
  pain: {
    title: "上一次最费时间或钱的是哪一步？",
    note: "选实际遇到的一项。没有项目经验也可以如实回答。",
    items: [
      ["capacity","端口带载、分辨率或位深算不准"],["picture","换卡后色差、低灰异常或上镜有条纹"],
      ["recovery","黑屏、错位或配置丢了，不知道怎么恢复"],["backup","备份怎么切换、怎么验收说不清"],
      ["control","多个信号源、拼接和坐席系统联调困难"],["cloud","远程发节目、对接平台或监控不可靠"],
      ["cost","看不懂报价差异，算不清备件和维保费用"],["market","难判断新品是否能交付、是否值得跟进"],
      ["other","其他问题"],["none","最近没遇到或还没做过项目"]
    ]
  },
  outcome: {
    title: "下一篇文章附什么，你最可能带到工作里？",
    note: "只选一项，我们会优先打磨读者真正会用的材料。",
    items: [
      ["example","带数字的完整算例或计算器"],["compare","同一条件下的产品对照表"],
      ["checklist","可以带到现场的排查或验收清单"],["quote","能填数字的报价与成本表"],
      ["evidence","官方规格、版本变化和出处"],["replay","真实项目的决策和复盘"]
    ]
  },
  article: {
    title:"读完 10G 直连这篇，哪种描述最接近你？",
    note:"只对这篇文章投票。还没读过可以返回首页。",
    items: [
      ["used","已经拿去核对选型或报价"],["changed","知道要多问一个条件了"],
      ["missing","还缺具体型号、走线或配置示例"],["unclear","仍分不清单口和单卡能带多少"],
      ["irrelevant","我的项目用不上"]
    ]
  }
} as const;
export type Step = keyof typeof choices;
export function validate(input: unknown): string[] | null {
  if (!input || typeof input !== "object" || Array.isArray(input)) return null;
  const object = input as Record<string,unknown>;
  const keys: Step[] = Object.hasOwn(object,"article") ? ["article"] : ["role","pain","outcome"];
  if (Object.keys(input).length !== keys.length) return null;
  for (const key of keys) {
    if (!choices[key].items.some(([id]) => id === object[key])) return null;
  }
  const counters = keys.map(key => key + "/" + object[key]);
  // Compare aggregate needs by role without a respondent or submission table.
  if (keys.length === 3) {
    counters.push("by-role/" + object.role + "/pain/" + object.pain);
    counters.push("by-role/" + object.role + "/outcome/" + object.outcome);
  }
  return counters;
}
