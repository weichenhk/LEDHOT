# 可选的读者调查

主站和全部订阅无需数据库。这一目录保存独立问卷的原创页面、问题定义、计票处理和建表 SQL。生产环境使用 Vinext / React 和 Cloudflare D1，通过 Sites 管理，不包含托管账号、项目标识、密钥或实际答卷。

- [选题调查](https://ledhot-readers.wavy-ball-6587.chatgpt.site/) 询问岗位、最近实际问题和期望材料。
- [10G 文章读后反馈](https://ledhot-readers.wavy-ball-6587.chatgpt.site/?article=10g)、[换卡复核](https://ledhot-readers.wavy-ball-6587.chatgpt.site/?article=card)和[维保估算](https://ledhot-readers.wavy-ball-6587.chatgpt.site/?article=service)分别计数，仅供看过对应文章的读者反馈。
- [公开统计](https://ledhot-readers.wavy-ball-6587.chatgpt.site/api/summary) 只返回达到 5 票的选项。为空并不一定表示零票。

问卷没有文本框，不收集姓名、机构、邮箱和联系方式。每次有效选择按选项和“岗位 × 单一选项”原子累加。应用数据库不写个人标识、IP、时间或逐人答卷。托管服务有可能记录常规访问日志。浏览器记住已提交状态，不能保证一人一票。不能把结果解释为对行业的随机抽样。

## 接入自己的问卷

在独立的 Vinext / Cloudflare Workers 项目中放入本目录的 `app`、`db`、`lib` 和 `drizzle`。复制主站 `web/logo.svg`、`web/matrix.webp` 到问卷的 `public/favicon.svg` 和 `public/matrix.webp`。注册 D1 绑定 `DB`，发布前在本地库执行一次初始化迁移，在部署的数据库通过迁移工具应用同一 SQL。生产版用 Sites 的 Vinext 模板，模板文件及部署配置不属于这份代码。

主站的 GitHub Actions 仓库变量 `SURVEY_URL` 指向你自己的 HTTPS 地址。Fork 默认不接入 LEDHOT 的调查。

## 验收

`POST /api/vote?check=1` 执行选项校验并读取数据库，不增加票数。所有有效组合以 [choices.ts](lib/choices.ts) 为准。开发时请在本地测试完整写入，验证拒绝额外字段与非本站请求，然后确认计数阈值。勿使用线上问卷制造样本。
