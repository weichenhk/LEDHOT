# 在自己的电脑上跟踪公司与报告

工作场景是每周打开一次电脑，看上次以来有哪些线索，核原文，再挑值得写的材料。规则、金额核对和选题整理均可独立运行。可选本地模型只给候选，不回写正式报告，不自动发布。

## Windows 快速入口

第一次使用需先按[项目说明](../README.md)创建 Python 3.13 虚拟环境并安装依赖。用 `pdftotext -v` 确认程序可用，本项目测试的 Windows 机器使用 Git for Windows 附带的工具。也可使用 Poppler 的 `pdftotext`。没有文本工具仍能查新闻、公告索引与原始链接。

| 双击根目录中的文件 | 会做什么 |
| --- | --- |
| [Update-Research.cmd](../Update-Research.cmd) | 读线上 LEDHOT 版本和公告索引。补齐缺少的报告 PDF。核对资料，打开本机研究台。 |
| [Check-Four.cmd](../Check-Four.cmd) | 从这台电脑直接补查诺瓦、灰度、卡莱特、凯视达及已识别的关联品牌，排除官网已被主站收录的项目。适合不想等下一轮网站采集时使用。 |
| [Read-Offline.cmd](../Read-Offline.cmd) | 使用缓存和已有 PDF。没有缓存也能浏览仓库内的报告索引。不会访问外部网络。 |
| [Analyze-Local.cmd](../Analyze-Local.cmd) | 先做常规更新，再使用本机模型处理最多 6 项未分析的文本。如果模型未准备好，页面会解释原因并保留规则结果。 |

在研究台，选择要查的公司或保留全部，按“新增与变动”缩小范围。第一次没有可比较的记录，只建基线。“本次新增”指本机新见，站点的编辑时间、发布会日期、公告日期和本机首次看到的日期要分开看。“查动向”合并主站解读和候选线索。筛选“站内解读”看前后对照，筛选“自动线索”核查新资料。在[全部公司时间线](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=timeline)也能查到完整的公司关系与原始出处。

切到 **核财报**，看“金额未匹配”。点击对应页码打开本地 PDF。先核实发行主体、期间、计价单位、合并范围和表头，再抄数字。用 **我的核实记录** 写下判断，点 **已选题**，导出带出处的 Markdown。浏览器记录依赖本机存储。移动页面或清理浏览数据前请导出。

联网时，如果站点快照超过 12 小时、时间异常或某个相关厂商来源未读全，研究台会在本机额外核查启用的官网。可用 `--direct` 主动补查，已暂停的渠道仍跳过。新闻只使用有效日期，与站内链接去重。目录只保留相对旧基线新增的名称。补查结果只进入本机队列，公网版本不变。

研究台在 `research-work/index.html`，同目录另有 `queue.json` 和 `待核材料.md`。材料缓存和本机建议在 `.cache/`。这些文件都不进入发布目录或 Git。自动生成的三个文件每次更新，个人长期笔记请另存。

## 只看某家公司，或读一份新文件

在项目根目录执行。Windows 也可用 `.venv\Scripts\python.exe` 替换下方的 `python`。

```sh
python -m ledhot.research --company novastar --company colorlight --open
python -m ledhot.research --offline --company digibird --pdf "小鸟科技年度报告.pdf" --open
python -m ledhot.research --offline --report colorH --model --limit 3 --open
python -m ledhot.research --offline --report novaH --page 11 --model --open
python -m ledhot.research --offline --open
```

- `--edition` 指定已有的 `api/v1.json`。只指定这个参数仍会查公告索引，需要完整离线请加 `--offline`。
- `--fetch-reports` 补齐缺失原件，默认命令行只读已有 PDF。更新和分析启动脚本已包含该参数。自动下载限于指定格式的巨潮资讯和东方财富 PDF 地址。文档大小上限为 64 MiB。自行指定的文件从本机读取。
- `--company` 可以重复使用。可选 `digibird novastar colorlight huidu kystar tricolor leyard unilumin`。`--report` 聚焦一份已收录报告，例如 `novaH` 或 `colorH`。`--page 11` 在指定的报告里只定位第 11 页的段落，可以重复传入不同页码。处理完成后再执行不带过滤条件的命令恢复完整视图。
- `--model` 才会启动推理。日常运行仅处理有正文的候选材料和适合抽取的报告片段，跳过只有标题的线索。只会请求本机回环地址，使用临时端口及进程内临时凭据，完成后停止进程。`--limit` 取 1 到 30，按公司、输入和提示版本复用结果，不重复消费同一段文本。公式、同比与总额核对用程序完成。
- 页面更新只影响本机。希望贡献资料时请按[图谱维护说明](company-atlas.md)另行提交，勿上传整份研报、私有文稿和工作记录。

## 指定一篇报道或本地材料

```sh
python -m ledhot.research --story hynamic-1321 --story huidu-ai --open
python -m ledhot.research --story hynamic-1321 --offline --model --open
python -m ledhot.research --company huidu --text "公开报道摘录.txt" --model --open
```

在站点详情链接中，`?story=` 后面的值是报道编号。指定报道会到已登记并允许读取的静态正文页取一小段，遇到只读到标题、版本不匹配或页面不可用时不推断改动。每次最多补取 6 篇，默认优先复用已有文本。例子中的灵石更新说明在同一页列出多个版本，按对应版本的起止行切开。

`Analyze-Local.cmd` 每次尝试补取最多 3 条未缓存的公开资料，可传入 `--excerpts 0` 改为只用现有缓存和标题。不会读取公众号登录态。对有权使用的公众号文章，可自行摘出相关段落，以 UTF-8 纯文本保存在仓库外。`--text` 要求指定一家企业，强制离线，每份输入只处理开头 1,100 个字符。本机生成的文件与笔记有可能包含输入原文，分享前请检查。

## 公开报告入口和误判边界

- 网站通过新闻、活动、公开下载表和公告建立候选。桌面版仅使用已有的东方财富公告缓存及已核实的材料，不再自动读取其联合公告页或新三板列表。索引窗口有限，发行人更名、摘要、重发及抓取中断都需要回原站确认。原件入口可用[巨潮资讯](https://www.cninfo.com.cn/)及[全国股转系统](https://www.neeq.com.cn/disclosure/announcement.html)。
- 已核版本以 SHA-256、主体和 PDF 页数比对。金额校验是在注明的页查完整数字。某页恰好出现该金额，不代表行名、列名以及计量单位都对。新 PDF 仅标出可能有用的页和段落，不填入发布表格。
- 最初 34 份参考报告的 163 个金额中，程序可在指定页直接匹配 158 个。扩充的 18 份 2025 年报另有 93 个金额，经单独核对在指定页全部匹配。合计 52 份报告，文字层直接匹配 251 / 256 个金额。另 5 个已逐页对照原表，包括洲明与利亚德 2025 三季报各两个，以及洲明 2026 中报第 27 页一个。这组数衡量的是这批文件的文字层，不代表一般提取精度。PDF 中一个收入单元格在文本层变成两行，右侧成本也同时换行。当前图谱采用原表人工核对结果，研究台继续标示需要查原件。可查看[原始报告](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=reports&company=unilumin&report=uniH)。
- 先将原文拆成带编号的连续片段。模型只选编号和动作类别，程序据此取回原句。业务线按公司图谱的词表标记。自动分流不接受不存在的编号或缺少相关动词的确定性回答。含表格特征的文字和财务栏目优先留给人工。扫描件、行列重叠、单位变化、人名与产品名混淆都可能导致错误。发布前仍需复核。

## 模型如何选

目前的默认方案没有按次 API 费用。可选模型为 [Qwen3-4B-GGUF](https://huggingface.co/Qwen/Qwen3-4B-GGUF) 的 Q4_K_M 量化文件，推理程序使用 [llama.cpp b13718](https://github.com/ggml-org/llama.cpp/releases/tag/b13718)。两者均从原发布方下载，按固定版本和摘要验证，不写系统环境变量，不随仓库分发。首次下载约 2.5 GB，分片合并时请预留 5.2 GB 空间。需要本地带宽、内存、电力和时间。

```sh
python tools/prepare_local.py
python -m ledhot.benchmark
python -m ledhot.benchmark --model
python -m ledhot.benchmark --headlines --model
```

下载中断可再次运行 `python tools/prepare_local.py`，从已写入的字节继续。准备脚本针对 Windows x64。开发小样在 [examples.json](../research/examples.json)，包括公开标题与对照原文整理的短句。输出在 `research-work/model-examples.md`。样例规模小且参与规则设计，只用于发现回归，不能用作生产准确率。

### 一次 Windows CPU 试跑

2026 年 12 月 26 日，Qwen3-4B Q4_K_M 使用 4 个生成线程和 6 个提示处理线程，生成温度为零。结果只描述这次测试，样例和提示语还会变化。

| 材料 | 规则符合预设 | 模型通过核验且符合预设 | 退回人工 |
| --- | --- | --- | --- |
| 16 条开发短例 | 16 | 15 | 1 |
| [12 个待核标题](../research/headlines.json) | 11 | 7 | 5 |

第二组取自一次四家公司合看中的最新 12 条带原题的待核报道，恰好涉及诺瓦、卡莱特和凯视达。按题名能确定的最低事实预先标记，只有“保障”“助力”等表述时不推断合同交付。规则与标签由同一开发过程产生，分数不代表独立盲测。第一组从加载到退出约 48 秒。第二组选择和抽取约 31 秒，另计模型加载。随后实际执行联网分析脚本，读取索引与资料、处理 6 条未缓存材料共约 82 秒，结束后确认本机服务退出。网络和硬件状况会影响耗时。

早期尝试让模型转写产品名称和证据，发生过把软件升级看成型号发布、把拼接器误放入收发控制的情况。改用原文编号后，程序从诺瓦中报第 11 页定位到泰山系列，第 10 页定位到 MX2000 Pro 的 IPMX 认证，第 13 页退回人工。再次处理同样三页没有发起新推理。用这套方法找原文有价值，自动判定上市日期、收入归属和设备互换性仍不可靠。

### 云端备选

[Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/) 提供按日的免费计算配额，超额是否继续及如何计费取决于计划。[Gemini API](https://ai.google.dev/gemini-api/docs/pricing) 的可用模型、免费层与数据使用条件也不同。需要账户、可用地区与配额，默认不接入。大规模使用云端分析前，对比每个正确候选节省的时间、误报成本和人工复核量，再决定是否值得开通。不会将本机 PDF、摘记和稿件上传至模型服务。
