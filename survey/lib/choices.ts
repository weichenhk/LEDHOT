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
  replacement: {
    title:"读完换卡复核这篇，你会怎么处理下一次维修？",
    note:"只对换卡这篇投票。没有相关经验也可以如实选择。",
    items:[
      ["card_used","已用复核单检查过一个箱体"],["card_record","会先补参数、亮度和校正数据记录"],
      ["card_model","还需要具体型号的恢复例子"],["card_unclear","仍不清楚配置与系数的区别"],
      ["card_na","目前没有这样的维修场景"]
    ]
  },
  maintenance: {
    title:"读完维保估算这篇，你会改报价中的哪一步？",
    note:"只对全包维保这篇投票。",
    items:[
      ["budget_used","已填入自己的工时或备件数据"],["budget_contract","会先确认剩余库存归属和补货条件"],
      ["budget_need","还需要更多实际成本项的例子"],["budget_unclear","仍不清楚库存和消耗的区别"],
      ["budget_na","目前不涉及维保报价"]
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
  const question = (["article","replacement","maintenance"] as const).find(key=>Object.hasOwn(object,key));
  const keys: Step[] = question ? [question] : ["role","pain","outcome"];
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
