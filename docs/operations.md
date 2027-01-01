# 运行和维护 LEDHOT

## 一次发布会做什么

`main` 存代码、规则和编辑补充，`data` 分支的 `reports.json` 存滚动索引，`catalog.json` 记录版本目录和首次观察日。部署目录是 `dist/`。推送到 `main` 且变更涉及站点、采集代码、专栏、数据或依赖时发布。手动运行始终允许。文档、测试或工作流配置单独改动时不触发站点发布。任务串行执行，避免两个版本同时写入。

每天按 UTC 04:37、12:37、20:37（北京时间 04:37、12:37、20:37，顺序跨日）安排三次更新。定时作业先读取主站 `api/v1.json`，同一周期内已有成功版本就跳过采集。主时点遇到缺失、离线或异常版本时允许刷新。推送、手动触发和主时点的显式重跑可直接刷新。

为防止 GitHub 漏触发，每个时点后 4 小时 40 分钟在同一工作流补查一次（UTC 01:17、09:17、17:17）。只有站点和仓库匹配、线上时间有效且距上次更新超过 12 小时，才补做本期更新。补查读不到有效版本时也跳过，不采集、不构建、不部署。正常每天仍只更新三次。若两次触发都错过，可手动补发或等下个周期。

**管理者手动刷新。** 在本机已登录 GitHub CLI 且有此仓库的运行权限时，双击根目录的 [Refresh-Public-Site.cmd](../Refresh-Public-Site.cmd)，或运行 `python tools/publish_once.py --publish`。它只运行当前 GitHub origin 的公开主分支工作流，不打包本机文件。遇到运行中任务，先等待该任务。发送响应丢失时只查结果，不自动重复提交。无参数运行只查询状态，用 `--watch 运行编号` 可复查上一次发布。自定义域名的管理者请在本机设置与站点一致的 `SITE_URL`。

[信源库](https://weichenhk.github.io/LEDHOT/?view=sources)显示本期更新方式。要追查具体运行，请读取[公开 JSON](https://weichenhk.github.io/LEDHOT/api/v1.json) 中的 `publication.trigger` 和 `publication.run`。打开对应的运行记录，确认事件为 `schedule` 且部署成功，才能认定该期是定时发布。若只执行了检查，构建日志会显示 `publish=false`，网站仍指向上一版。工作流处于启用状态本身不能证明已经发布。

1. **build** 使用只读仓库权限，执行测试、加载上一版索引、读取信源并检查发布文件。只接受注册域名的文章链接，仅公司公告保留受限编号及页码参数，下载或产品列表可保留原文定位片段。未设永久访问密钥。
2. **deploy** 通过 GitHub 自带的 Pages 权限发布静态文件，不从网络执行采集到的内容。
3. **archive** 对照本次构建的运行编号和文件摘要，核对上线的 HTML、JSON、RSS、站点地图、脚本和下载文件，再把发生变化的公开元数据提交到 `data`。主仓库历史缺失、被其他进程推进或与线上不符时停止归档。`data` 不触发发布。

运行 `python tools/check_site.py --url 主站网址` 可复核主站。离线构建只供本机检查，不用于上线。要回退，用经过复验的提交重新构建，保留历史与当前来源限制。不要用公开回退发布已经暂停的内容。


本项目面向 GitHub 公开仓库。[Pages 配置](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)和[标准 GitHub 托管 runner](https://docs.github.com/en/billing/concepts/product-billing/github-actions)足以支持初始规模。注意 [Pages 使用限制](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)和[定时任务说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)。高负载时触发可能延迟或被跳过。公开仓库连续 60 天没有活动时，GitHub 可能停用定时任务，可在 Actions 中重新启用。超过 12 小时未更新会提醒延迟，超过 18 小时提示可能漏发。更新时刻超过本机时钟 10 分钟按异常处理。

## 数据与选稿

[发布范围](../ledhot/publication.py)与[解析器登记表](../ledhot/sources.py)分离。新增来源默认不发布，各来源的条款依据见[信源说明](sources.md)。暂停的来源不发起请求，也不从旧索引和产品目录回填。行业媒体显示原标题和原文链接，少数来源只提供编辑整理的主题、日期和出处。披露数据以发行人原件为准，部分报告需按代码、日期和页码自行定位。滚动索引、网页、API 与 RSS 只应包含愿意公开的字段。历史提交依然可查。第三方材料的权利不随代码许可证转移。

- 采集器自报身份，先读 robots.txt，同一来源顺序访问，单个入口有大小、超时和重试限制。遇到明确禁止的路径就跳过，遇到 403 或 429 将停止本轮该来源的后续访问。下载只用于解析，正文不持久化。Brompton 列表没有日期，每轮只读取至多四个同站新文章的日期。半导体照明网曾出现 HTTP 200 的错误页，采集时会抽查新链接的标题。已确认不应展示的地址在 [exclusions.json](../data/exclusions.json) 中登记。
- 全部资讯收录近 45 个自然日，专业显控保留近 365 个自然日。条目必须有日期且主题与 LED 或专业显控相关，最多 1,600 篇。日期来自 RSS 时间、公开列表日期或站点的日期型路径。资讯列表是最近报道的时间线，原始事件有可能早于该日期，回溯范围内的资料取决于公开列表能读到多少历史。仅有日期时站内保留空的时分，RSS 的 `pubDate` 使用当地日界，便于阅读器排序。
- 同一链接只保留一条。标题做 Unicode 归一化，再在 7 天内检查相同或高度相似的报道。数值及部分表示颜色、型号、进展或否定的词不同会阻止自动合并。仅与组内首条对照，避免传递合并。跨语言和复杂的同一事件可在 [notes.json](../data/notes.json) 明确指定。仅当已采集到至少一条对应报道时才使用补充内容。
- 多源热点按不同出版方数量排序，计数对象是发布主体，不能说明记者独立核实过事实。热门排序中，额外出版方每家增加 3 分，最多计 3 家。募集资金等例行公告和主题索引减 8 分。厂商来源加 2 分，新品或技术加 2 分，包含特定数字单位及有摘要各加 1 分，每过一日扣 2.5 分。编辑推荐权重仅在最新报道当天和之后三个自然日有效。焦点与简报优先覆盖不同分类。
- 简报基于当次可查的事件生成，按组内最新报道日期分组，后续报道和更正可能令历史简报变化。过期后可通过 `data` 的提交历史查回当时的原文链接。
- 诊断时先比较信源列表、采集日志和过滤结果。来源有新闻但没有入选，可能是被排除的宣传、无明确日期或缺少 LED 相关信息。

## 显控、专题和订阅

首页按新品、技术动向、财报重点排列。

- **一句话变化**写在 [notes.json](../data/notes.json) 或 [control.json](../data/control.json) 的 `shift` 字段，不超过 80 字，只写原文能证明的差别。厂商自己说的要写“厂商称”，原文没给对比就直说。采集器不会自动写这一句，没写的新消息只列标题。
- **英文首页**顺序相同。每条在 `shift` 旁边写 `en`，里面放 `title`（90 字符内）和 `shift`（190 字符内），没写 `en` 的不上英文首页。财报的英文在 [earnings.json](../data/earnings.json) 各项的 `en` 和顶层的 `next_en`，改中文时一起改。
- **财报重点**在 [earnings.json](../data/earnings.json)。收入和同比取自已核对的[定期报告](../data/atlas/reports.json)，利润、成本和上年同期数按季报原文填写。构建时会重算同比和毛利率，对不上就停止发布。编辑判断放在 `inference`，页面标为“推断”。每季报告出齐后整份更新，上年同期为负时同比按绝对值计算，与公告一致。

关注公司、关键词和专题的操作只记录在浏览器，不同关注项取并集，保存的单项组合内取交集。岗位和动态类型可以叠加筛选。员工关心的兼容边界、现场调试条件与经营者对交付和成本的判断，用独立的编辑补充表达，不代表任何企业的内部口径。

公司图谱按业务环节展示，默认不选定公司。显控焦点优先考虑时效、更新类型、摘要和编辑判断，同一家公司重复出现时优先留出其他公司位置，厂商品牌没有固定加分。自选公司保存在网址的 `vs` 参数，查询和关注不依赖账户。旧比较链接中的 `anchor` 只用来恢复原有的一列，旧时间线保留明确选定的公司。

[图谱收录与核对规则](company-atlas.md)说明两种公司资料结构、来源和统计边界。新增品牌记录会进入搜索、公司筛选和 RSS。官网采集需另在 [sources.py](../ledhot/sources.py) 注册，提供可离线运行的测试。公司订阅汇总全行业和显控报道，没有符合条件的报道或目录变化时可以为空。`events[].companies` 标识报道关联的企业，`control` 仅为专业显控报道提供岗位和业务信号。厂商转载其他厂商的消息时，出版方与报道主体分开。A 股公告入口由有证券代码且明确登记交易所的记录生成，按代码和公告抬头核对归属。

[产品跟踪](../ledhot/catalog.py)提取公开型号和软件版本，不下载或执行程序。成功读取建立基线，之后遇到未见过的名称记为目录新增。页面结构损坏或读取失败时沿用历史，条目消失不表示停产。对照采用首次成功读取到的公开网页名称，未查到发布日期的内容与正式发布区分展示。首次记录的名称可能来自改名、页面调整或历史版本上架。除首轮建档外，检测到的新名称会写入版本、显控及对应公司的 RSS。若尚未观察到变化，版本订阅可以为空。

公开调查单独托管，见[计票与隐私说明](../survey/README.md)。只有读者主动打开问卷才会访问问卷服务。主站不把关注、收藏、搜索和选题夹发送给它。

产品、交付和经营岗位还可以按需订阅各自的 RSS，分别为 [产品研发](https://weichenhk.github.io/LEDHOT/feeds/roles/product.xml)、[工程交付](https://weichenhk.github.io/LEDHOT/feeds/roles/field.xml)和[经营决策](https://weichenhk.github.io/LEDHOT/feeds/roles/business.xml)。如设置了对应岗位的人工编译提示，会在订阅描述中明确标为编辑建议。

## 读者留言

每页最下面有一个不用注册的留言框，只有正文必填。GitHub 留言是第二选择，用 [hello.yml](../.github/ISSUE_TEMPLATE/hello.yml) 这张表。离线版、复刻的站点和没开脚本的浏览器只显示 GitHub 入口。

后台在 [feedback](../feedback)，单独部署在 Cloudflare 免费额度内，和网站发布无关。网页发到 `ledhot-notes.pages.dev`，它转给不对外的 Worker `ledhot-notes`，先存进 D1，再发邮件给维护者。workers.dev 在大陆基本打不开，所以用 pages.dev 做入口。

- 存正文、联系方式、所在页面、时间和国家或地区。不存 IP。改了存的内容，要同时改留言框下的说明。
- 防垃圾靠来源检查、隐藏格子、每个地址每分钟 3 条和全站每天 100 条，没有验证码。
- 收件和发件地址是 Worker 的密钥 `MAIL_TO`、`MAIL_FROM`，不进仓库。发信失败时 `mailed` 为 0，留言还在表里。
- 部署后台：在 `feedback/` 运行 `npx wrangler@4.177.0 deploy`。入口只有 `door/_worker.js` 一个文件，用 Pages 的部署接口上传，平时不用动。
- 看没发出的留言：`npx wrangler@4.177.0 d1 execute ledhot-notes --remote --command "SELECT * FROM messages WHERE mailed = 0"`

## 中英文指南

中英文内容共用这个仓库、一个采集任务和一份静态发布物。中文站保留根目录，英文首页在 `en/`，中文维保算例在 `guides/led-maintenance-cost/`。迁移整个站点时用 `SITE_URL` 指定 HTTPS 根地址并重新构建。部署时保留目录结构，英文页面引用站点根目录的样式、脚本、图标和询价单，不能只复制 `dist/en/`。

- [页面清单](../ledhot/guides.py)逐项指向[公开模板](../web/guides)。新增指南时核对原始材料、版本和示例假设，填真实核对日，补首页入口及发布检查。日常采集不更新文章核对日期。正文与原始算例在 HTML 里，计算增强在[本地脚本](../web/guides.js)里。输入数字不写入网址、存储或服务器。
- 英文首页从当期显控相关事件中每组取一条最新的英文来源原题，按该报道日期排序，最多 24 条。新闻与原厂主张链接到原站。英文订阅 `en/feed.xml` 同时列原创指南和这些出处。没有英文动态时仍可读指南。中文来源不能直接放入英文原题列表。四家版本观察由编辑核对中英文原件后单独写入指南，新闻更新不会自动重写版本判断。
- 原创订阅 `guides/feed.xml` 和 `en/guides.xml` 只收对应语言的实务文章。仅在两个版本完整对应时才在 `PAIRS` 注册，生成互指和自指的 `hreflang`。切换语言和复制链接只保留站内列出的段落，不携带查询字段、计算输入、项目名称或本地文件路径。站点不接广告和访问统计。
- H2 工具按 V1.18.0 增强光纤发送卡的主口和每口限制核算，不在型号未知时默认指定接收卡。历史总量表单独对照。改数据时同步核对日期、版本证据、角标、图谱和中英试算。换卡单不保存勾选。维护者可在有 Chromium 和 Playwright 的环境运行 `python tools/check_guides.py --output .work/field`，用本机文件夹保留测试打印件。
- 分享图由 `tools/guide_cards.html` 排版，使用本地 Chromium 运行 `python tools/render_guide_cards.py` 更新。若规格、版本或标题改变，须同步核对卡片文案。普通构建只复制指定的 PNG，不调用浏览器。社交平台是否展示、何时刷新缓存取决于各平台。
- 站点地图只列固定内容网址。每页有自己的规范地址。GitHub 项目子路径生成的 `robots.txt` 不能代替主机根路径规则。发布后可在站长工具核实规范页和索引状态。RSS 和网页标题的显示不能证明已被搜索引擎收录。
- 只读公开模板与本次采集结果。没有广告脚本、付费表单或访问统计。准备对外的页面请勿包含报价私件、站主经营记录、商业试价或未公开稿件。双语询价单使用带 UTF-8 标识的纯文本，方便浏览器和桌面客户端识别中文。

按 README 构建后运行 `python tools/check_site.py`。另装有 Playwright 和 Chromium 的环境可运行 `python tools/browser_check.py --guides-only --widths 320 390 768 1440`。离线构建会用显式文件名，既检查本地 HTTP 访问，也检查直接打开文件时的中英文跳转。完整浏览器检查省略 `--guides-only`。

### 报价、配屏与试算入口

| 现场问题 | 中文路径 | 英文路径 |
| --- | --- | --- |
| 调试电脑找不到发送卡，或显示 No Screen | `guides/novalct-screen-configuration/` | `en/novalct-screen-configuration/` |
| 询价漏了哪些项目，折合每平方米多少 | `guides/led-display-quote/` | `en/compare-led-wall-quotes/` |
| 屏幕尺寸、原生分辨率和网口数怎么算 | `guides/led-display-calculator/` | `en/led-wall-calculator/` |

- [双语报价明细表](../web/led-wall-quote.xlsx)只部署空白模板。每家一份，按同币种、同交付范围比较。非计价项留空数量与单价，已含项另填所归属的行。未知必需费用留待核。公开报价的美元样例、模拟另计费用和读者自填项目相互分离。
- 计算器按箱体点阵计算像素。按尺寸排箱时，限制在范围内向下取整，要求至少覆盖则向上取整。`?example=p2` 与 `?example=mx40` 只代入固定公开算例，保留无参数的规范网址。1∶1 结果按整箱数给出理论下限。现场主备拓扑、端口组配、机身和信号约束需另核。
- NovaLCT 页面链接原厂软件目录。步骤注明手册版本及 PDF 页序，更新版本时要重新核对菜单、设备范围和读写动作。请勿上传安装包或客户配置。

### 上线后如何确认搜索需求

1. 站主在 [Search Console](https://search.google.com/search-console/) 添加实际的[网址前缀](https://support.google.com/webmasters/answer/34592)。本仓库默认地址为 `https://weichenhk.github.io/LEDHOT/`，保留路径大小写和末尾斜杠。已有正确资源可直接查看。
2. 若选 [HTML 标记验证](https://support.google.com/webmasters/answer/9008080)，可在仓库的 Actions 变量 `GOOGLE_SITE_VERIFICATION` 中填本站验证码的 `content` 值。仅填该公开标记的值。变量为空时，默认地址使用 `ledhot/build.py` 中 `SEARCH_TAGS` 的标记，其他地址不写标签。构建只在在线版首页写入。发布后核对首页源代码，再由站主确认验证并保留标记。更换站点或账号时重新核对归属。
3. 提交实际站点根地址加 `sitemap.xml`。用网址检查核对 Google 选择的规范网址和收录状态。按[单个页面筛选查询词](https://support.google.com/webmasters/answer/17011259)，记录相同地区、设备及完整窗口的展示、点击、点击率和平均排名。匿名查询可能缺行，不能把查询表与网页表逐行匹配。
4. 首次收录后可先按相邻 28 天比较。未收录先查抓取。已有展示、点击少时，查看相近排名下的真实问法是否与标题和答案匹配。出现持续的具体问题且有一手依据再扩写。搜索数据只说明发现与点击，实际使用效果需要读者另行反馈。

## 写作流程和数据隔离

[写作台](column.md)内置公开问题库和当次索引。部署构建不会读本地作者稿件。新增功能时，保留 `tests/test_studio.py` 中的私稿隔离测试。写作台只负责资料编排、编辑、预览和复制，读者回访和公众号发布由作者控制。

## 公开接口

网站路径均相对项目根目录，独立部署可切换到自己的站点。

| 路径 | 返回内容 |
| --- | --- |
| [api/v1.json](https://weichenhk.github.io/LEDHOT/api/v1.json) | 整个滚动索引及来源状态，无需令牌 |
| [api/atlas.json](https://weichenhk.github.io/LEDHOT/api/atlas.json) | 公司、产品线、沿革、定期报告、解读、待核线索，详见[图谱维护](company-atlas.md) |
| [feeds/atlas.xml](https://weichenhk.github.io/LEDHOT/feeds/atlas.xml) | 图谱中各家有日期的解读、公告与线索。同一篇跨公司报道只发一次 |
| [feeds/rivals.xml](https://weichenhk.github.io/LEDHOT/feeds/rivals.xml) | 兼容已有订阅，保留诺瓦、灰度、卡莱特和凯视达的解读及待核线索，保留实际日期类型与原文 |
| [control.xml](https://weichenhk.github.io/LEDHOT/control.xml) | 最近 60 条专业显控消息 |
| [products.xml](https://weichenhk.github.io/LEDHOT/products.xml)、[technology.xml](https://weichenhk.github.io/LEDHOT/technology.xml) | 产品动态、技术进展。产品动态包括展会展示和下载页更新 |
| `feeds/novastar.xml`、`feeds/fiber.xml`、`versions.xml` | 各公司和各专题单独订阅，页面可复制链接 |
| [feed.xml](https://weichenhk.github.io/LEDHOT/feed.xml) | 最近 60 个事件，链接指向原始报道 |
| [daily.xml](https://weichenhk.github.io/LEDHOT/daily.xml) | 最近 30 期简报，链接指向所选日期 |
| `?story=<id>` | 查看事件摘要、全部报道和补充出处 |
| `?view=daily&day=YYYY-MM-DD` | 当天的简报 |
| `?q=接收卡`、`?topic=Micro+LED`、`?category=技术进展` | 可分享的搜索或过滤条件 |

`events` 为近 45 天的事件，`archive` 为更早的专业显控事件。`control.ids` 及 `desks.<slug>.ids` 引用这两组中的事件。`control.catalogs` 包含产品目录与近期变化。`updated` 为带时区的构建时间。每条 `events[]` 包含 `id`、`title`、`summary`、`shift`（编辑写的变化，可能为空）、`category`、`tags`、最近一篇的 `day` 与 `time`、最早一篇的 `firstDay`、去重后的出版方数 `publishers`、`reports` 公开索引记录（部分为主题标签）和可选 `references`。每篇记录的 `source` 指向 `sources[].id`。`focus`、`hot` 与 `briefs` 中存放事件 ID。事件 ID 用于本期索引内定位，归并纠正和滚动淘汰后可能变化，引用以原始 URL 为准。

**日期和分类如何引用**　`category` 为兼容原有链接保留历史筛选值，包括“新品发布”。这类记录也包括软件和展会消息。读者看到的变化性质取 `badge`，日期说明取 `dateline`。RSS 的单条分类也使用 `badge`。`day` 仍用于按最近报道日排序，第一条 `reports` 可能是更早的中文厂商原文。导出时逐条保留来源和日期。

有可靠原件时，可在既有编辑条目中补充 `"milestone": {"label": "论文发表日", "day": "2026-12-02"}` 和对应出处。公司图谱已有一条对应解读时，优先使用那条解读的日期依据。仅有报道日期时保留报道日期。

## 网站没刷新，先看哪一层

| 可见现象 | 从哪里查 | 下一步 |
| --- | --- | --- |
| 没有定时事件 | [只列 schedule](https://github.com/weichenhk/LEDHOT/actions/workflows/publish.yml?query=event%3Aschedule) | 查默认分支、工作流是否启用和 GitHub 服务状态。没有事件就没有执行到 Python 的时段判断。 |
| 定时检查成功，但其他任务跳过 | 打开 `build` 的 Skip duplicate scheduled editions 日志 | 查看上次成功时间是否已经在当前八小时周期内。这种跳过符合设计。 |
| 出现排队、失败或计费提示 | 打开该次运行的注释和各 job 的日志 | 核对运行器、仓库可见性、账单类型、缓存和产物。 |
| 新版已经部署，但厂商没有新消息 | 比较 [站点索引](https://weichenhk.github.io/LEDHOT/api/v1.json) 的更新时间和[信源库](https://weichenhk.github.io/LEDHOT/?view=sources) | 先分清来源失败、没有符合条件的消息和已合并的重复报道。 |

本站默认使用公开仓库中的标准 GitHub 托管 Ubuntu 运行器。[GitHub Actions 计费规则](https://docs.github.com/en/billing/concepts/product-billing/github-actions)区分免费标准运行器和需要计费的计算、存储。公开仓库的标准运行器不扣每月包含的计算额度。不能因为其他项目用完了额度，就推断这里没有定时事件。GitHub 调度可能延迟或丢弃，请分别核对事件、运行结果和发布后的时间。

## 哪些部分可以独立迁移

- **采集和编译**使用 Python，读取登记来源，输出静态目录。换网站托管商并不会改变采集触发方式。要保留版本变化历史，迁移时一起保留公开元数据分支。
- **公开站点**可以直接搬运 `dist/`，并重新配置部署根地址和订阅地址。已有订阅者需要稳定域名或长期重定向。把公开的 JSON、RSS 和有原始出处的资料与私有账户数据隔离。
- **商业服务**上线前检查 [GitHub Pages 使用限制](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)。以商业交易或商业 SaaS 为主要目的的服务要使用适合该用途的托管。若有付费内容，权限判断、支付回调、会员数据和内容访问均在服务端完成。静态页面只隐藏按钮无法保护已经公开的 JSON。
- **评估备用触发方式**时，先核对所在账户的共享额度。按当前 [Workers 限制](https://developers.cloudflare.com/workers/platform/limits/)，免费计划每个账户有 5 个定时触发器，单次最多 50 个外部子请求，不能原封不动在一次免费调用里请求本站 60 个登记入口。若由外部服务只负责通知 GitHub 开工，还要处理 [Actions 写权限](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)、防止双触发和凭据轮换。不得把个人登录令牌打包进前端或发布物。迁移时勿修改其他应用的路由、全局限额或 DNS。

## 故障与回退

- **个别来源不可用**时沿用仍在保留期内的历史，信源库显示本次状态，Actions 日志给出入口和失败原因。检查源站的访问规则和列表结构，不绕过验证码、登录或付费墙。
- **工作流在 build 阶段停止**时网站保留上一版。当可读取来源不足半数、中文来源全部失败、本轮没有近七天可收录的报道、整期不足 8 篇，或本期相对有效历史异常减少超过 35%，检查 [Actions](https://github.com/weichenhk/LEDHOT/actions/workflows/publish.yml) 日志，排除原因后重跑。
- **deploy 成功但 archive 失败**时页面已上线，检查 `contents: write` 及 `data` 分支保护。可以下载当次 reports 产物比对。切勿强推覆盖后来新增的索引。
- **撤回代码变更**时在 `main` 用 `git revert <commit>` 恢复需要的版本后正常推送。**修正错误事件**时修改编辑补充或过滤规则并验证重建，避免删除历史后被同一个源再次采回。
- 绑定自有域名后，将仓库 Actions 变量 `SITE_URL` 设为实际 HTTPS 站点根地址，含子目录。默认根据 `GITHUB_REPOSITORY` 推断地址。
