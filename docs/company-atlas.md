# 公司图谱怎么用，收录范围怎么算

[按业务环节找公司](https://weichenhk.github.io/LEDHOT/?view=atlas) · [全部公司动态](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=timeline) · [公司沿革](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=history) · [原始数据](https://weichenhk.github.io/LEDHOT/api/atlas.json) · [图谱 RSS](https://weichenhk.github.io/LEDHOT/feeds/atlas.xml)

**按项目要解决的问题选公司。** 例如改造一块 LED 墙，先查屏厂的箱体和模组，再查接收卡、视频处理与驱动，最后核对备件、供电和兼容条件。默认页不预选厂商，也不按报道数量、收入或市场份额排行。

1. 点[控制与收发卡](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=compare&line=card)查型号和来源。点公司进入该环节的产品说明，点“业务全景”查其他业务。集成在屏内或机框里的发送功能会标为“集成”。
2. 展开“自选公司对照”，搜品牌或型号，勾选两家以上。试试[五套显控产品](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=compare&vs=brompton,colorlight,megapixel,mooncell,novastar)或[三家屏企](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=compare&vs=absen,leyard,unilumin)。每列使用相同格式，“未核实”只说明资料不足。
3. 切到“变化时间线”或“业务沿革”，自选范围随网址保留。按“新品与改动”查收发卡变化，展开 HCF10 看此前的 HC6、光纤接入位置和待核条件。按“明确修复”只看有资料支持的修复项。
4. 生成简报时保留筛选、时间和出处，已核解读与待核线索分开。选择超过 10 家时简报略去没有解读的空段落。组内同一报道只计一次，也能从相关公司的单独入口查到。
5. 关注一组公司不会清除旧关注。个人关注保存在本机，分享网址不会分享个人记录。OPML 导出所选公司各自的 RSS，图谱 RSS 汇总有日期的解读和线索。原四家公司合订的 [rivals.xml](https://weichenhk.github.io/LEDHOT/feeds/rivals.xml) 保留原订阅范围。
6. 将有用材料“带到写作台”，按读者问题核对变动、影响和待确认项。资料、草稿和关注只保存在本机，换设备前请导出。

## 收录依据与缺口

截至 2026 年 12 月 27 日，共 **145 条公司与品牌记录、17 个业务环节、221 条产品线**。同一公司可以跨多个环节。每条产品线都列出代表产品或系列、用途、工程核对问题和公开出处。厂商给出的参数或案例未经过本站独立实测。

| 核对范围 | 用什么发现缺项 | 在图谱里能查到什么 |
| --- | --- | --- |
| 控制和接收端 | [Futuresource 对第三方与内置控制的区分](https://www.futuresource-consulting.com/the-source/industry-pulse/the-controller-is-the-next-battleground-in-direct-view-led/)、[ISLE 产业链展品](https://www.isle.org.cn/news/detail/news?id=3776) | 灵星雨、仰邦、熙讯、中航、摩西尔、Brompton、Megapixel 等。集创北方同时有驱动芯片和控制板卡，原资料可在该公司官网按 2026 年深圳 ISLE 展品（稿号 698）定位。 |
| 视频处理、分布式与播控 | [ISLE 视听集成展品](https://www.isle.org.cn/news/detail/news?id=3775)、[中国光学光电子行业协会团体标准的起草单位](https://www.coema.org.cn/uploadfiles/attached/file/20250902/20250902085245_35036.pdf#page=3)与厂商目录 | 巴可、科视、迈普视通、视诚、唯奥视讯、魅视、大因、快思聪、Disguise、PIXERA 等。视听端点、媒体服务器与屏端收发卡分别列示。 |
| 屏体与终端 | [TrendForce 公布的 2023 年小间距厂商样本](https://www.trendforce.com/news/2024/09/30/trendforce-2025-global-led-video-wall-market-outlook-and-price-cost-analysis-to-infinity-and-beyond/)、[ISE 2026 报道](https://www.ledinside.cn/showreport/20260205-61049.html) | 历史样本点名的十家都能查到。沿用利亚德、洲明，补入艾比森、强力巨彩、海康威视、三星、海佳彩亮、高科、LG 和大华。另查影院、体育、透明屏、租赁和会议市场。该样本仅用于查漏。 |
| 驱动、芯片、封装、电源和检测 | [ISLE 2026 展会现场](https://www.ledinside.cn/showreport/20260309-61221.html)、[InfoComm 2026 展品](https://www.ledinside.cn/showreport/20260622-61918.html)、[上游厂商产品资料](https://www.mblock.com.tw/cn/Driver_ICs/LED_Driver_ICs/detail/92) | 可分别查聚积、明微、三安、国星、晶台、芯映、明纬、创联、ASMPT 和校正测量厂商。可从芯片追到模组，不能仅凭同台展示断定采购关系。 |
| 照明、车载、背光 | [照明展报道](https://www.ledinside.cn/showreport/20260313-61253.html)、[ALE 车灯展](https://www.ledinside.cn/showreport/20260327-61415.html)、[京东方背光产品](https://www.boe.com/businessGroup/MLED_TV) | 照明可查昕诺飞、欧普、雷士、佛山照明与 LEDiL。车灯可查小糸、海拉、法雷奥、星宇和晶科。电视背光与 LED 直显分开。 |
| 微显示与光通信 | [光博会 AR 产业链样本](https://m.ledinside.cn/showreport/20260914-62549.html)、[光互连报道](https://www.ledinside.cn/news/20260915-62563.html)、[厂商联合演示](https://www.ennostar.com/en/news/news/69ccc6d4ae09d) | 分开查 JBD 光引擎、雷鸟眼镜、思坦微显示、Avicena 光互连，以及富采、友达、鼎元在演示中的不同角色。 |

**每家都可以查产品和出处。** 其中 14 家接入了厂商动态，7 家有产品或版本目录跟踪，24 家已有财报原表。其余记录可匹配行业媒体的标题和人工核过的报道。资料覆盖可以重叠，最近没有新闻的公司也可以查代表产品。集团与品牌的归属可从 [18 条关联记录](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=links)核对。

- 先从行业研究、展会或既有报道找候选，再回原厂产品页、公告、标准或能定位到型号的展商资料核对。三篇综合展会报道增加逐公司归属，名单只点到公司时保留公司层面。展会与媒体的名单都有选择偏差。
- 检查反例。一个名字含“显控卡”的报道可能谈的是液晶面板。比如[宇隆科技招股意向书第 41 页](https://static.cninfo.com.cn/finalpage/2026-12-15/1225726462.PDF#page=41)说明其主要产品用于 LCD、OLED 等面板，未将该报道作为 LED 收发卡证据。普通灰度、相机像素数和星级评价也不应被当成品牌。
- 全行业和专业显控共用公司图谱。选[全行业的海信](https://weichenhk.github.io/LEDHOT/?view=home&company=hisense)可查电视背光，选专业显控时保留商用显示相关报道。各地集成商、更多元器件及区域品牌仍有缺口，欢迎[提交带公开产品出处的线索](https://github.com/weichenhk/LEDHOT/issues/new/choose)。

## 公司、品牌和合作关系分开查

- [视源与青松](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=links&entity=cvte-brands)、[雷曼与康硕展](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=links&entity=ksz)在集团档案里保留品牌和产品。华灿光电独立披露业绩，和[京东方的控股关系](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=links&entity=boe-hc)单列。
- [小糸、日亚和英飞凌](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=links&entity=car-light)分别涉及灯具、像素光源和驱动集成。联合开发、展会展示和量产采购需要不同证据。

[品牌关系](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=links)列出有原始资料支撑的主体。查诺瓦也可看[北京嗨动](https://www.hynamic.cn/Page/page/catid/1/cid/2.html)，查小鸟要看[羽控](https://www.yukit.com.cn/products)，查凯视达还可看[湖南泊湾](https://www.kommander.com.cn/content/cshow/pid/6/cid/17.html)。官网条目仍保留实际发布方，关注上层公司即可一起收到。合作公告单独标记，避免把伙伴当成子公司。

- [诺瓦 2026 中报第 11 页](https://static.cninfo.com.cn/finalpage/2026-08-22/1225490168.PDF#page=11)介绍北京嗨动的泰山光纤坐席系统。[案例页](https://www.hynamic.cn/index.php/Cases/caseDetail/catid/8/id/19.html)进一步说明 KVM、解码、拼接和 LED 发送的组合。与[小鸟光纤坐席](https://www.digibird.com.cn/products/69)及[羽控 V 系列](https://www.yukit.com.cn/products/59)对照时，先把上墙、键鼠接管、备份和接收端兼容写成同一套项目任务。不能仅凭控制器的 IPMX 认证判断整套坐席能力。
- [小鸟、利亚德与武汉利亚德羽控](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=links&company=digibird&entity=joint)的路径由双方关联交易附注交叉核实。销售方、采购方和金额各自标注，不能叠加为一个项目的订单金额，也不能从“采购商品”推断具体型号。
- 已接入采集的公司会标注本轮登记来源是否读全。若遇连接问题，历史材料与上次完整读取时间分开显示。读取成功也不说明已覆盖公众号和所有新品。官方更新说明有时在下载页里，点链接查说明，系统只取公开文本，不下载软件。

## 两种时间，一条证据链

- **变化时间线**按原始材料能确认的日期排序。厂商发布会、媒体报道、下载表更新、报告披露、首次观察分别标明。单篇材料可关联多条产品线。多项解读也可引用一份报告。
- **业务沿革**按资料提到的事件年月，或报告所属年度回看。例子是诺瓦的 MX2000 Pro 在 2 月获得 IPMX 认证，半年报于 8 月披露。年份筛选展示已摘录的历史节点，不能还原当日全量目录。出处如果只有年份，就保留年份。
- **业务全景**是最近一次人工核实的代表产品图。厂商分类保留在分支里，跨企业对照使用十七个业务环节。一个型号可以在多个维度发挥作用。整机上的集成能力应另标，不能假定可单独采购。
- **自动线索**来自新闻和目录快照。首次建立目录不推送“新产品”，名称改动也不证明首发或停售。标题里有公司名不等于确认合作。只有来源中有明确行为，才给出相应判断。站内同时显示资料核对日期和采集日期。

| 问题 | 可以确认 | 还缺什么 |
| --- | --- | --- |
| [HCF10](https://en.colorlightinside.com/news/technology/15622.html) 算全新业务吗 | [卡莱特中报第 11 页](https://static.cninfo.com.cn/finalpage/2026-08-15/1225475535.PDF#page=11)已列出 HC6。这次看到光纤进箱体的新型号。 | 同位深、帧率、驱动芯片下的能力和供货清单。没有替代旧款的结论。 |
| [凯视达 V3.3.1](https://www.kystar.com.cn/Down/82.html) 修了什么 | 下载中心列出版本及适用系列。 | 发行说明、兼容范围与已解决问题。末位版本号不能证明只做修补。 |
| 什么可标“明确修复” | [NovaLCT V5.9.3](https://en-website001.oss-us-east-1.aliyuncs.com/Specification/NovaLCT%20V5.9.3%20Release%20Notes.pdf#page=27) 和 [V5.9.4](https://en-website001.oss-us-east-1.aliyuncs.com/Specification/NovaLCT%20V5.9.4%20Release%20Notes.pdf#page=27) 的 PDF 第 27 页均列出 DP3269S 配置文件回读修复。 | 不能据此判定修复始于 V5.9.4。固定同一套设备和配置，在备机对照两版的回读结果。 |
| 同一公司是否跨出原有业务 | [卡莱特公司简介](https://www.colorlightinside.com/about/index/)将算力与芯片生态追溯到 2025 年，[中报第 12 页](https://static.cninfo.com.cn/finalpage/2026-08-15/1225475535.PDF#page=12)进一步介绍络书智算。 | [12 月调研记录第 3 页](https://static.cninfo.com.cn/finalpage/2026-12-02/1225704458.PDF#page=3)披露，截至 10 月络书智算累计营收 160.47 万元。仍需核对持续订单与集团合并口径。 |
| 屏厂是否改变供应边界 | [洲明的中报解读](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=timeline&pick=uni-gpmi)指出 GPMI 方案集成了发送、接收和转接部件。 | 适用整机、外购情况、服务替换边界。不能推断第三方系统卡已全部退出。 |

## 比较收入前先核对原表范围

[卡莱特](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=reports&company=colorlight&report=colorH)对接收卡、发送器单列，[诺瓦](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=reports&company=novastar&report=novaH)按显示控制系统列示，[小鸟](https://weichenhk.github.io/LEDHOT/?view=atlas&mode=reports&company=digibird&report=birdH)则把 LED 控制与多种集中式设备合列。几个分母不同。一份表的同一行也可能对应图谱中的多条分支。页面保留原名称、金额、比例、页序和链接，不跨行估算具体型号的成绩。

- **24 家发行主体，52 份报告。** 原有的 6 家保留跨期数据，新增 18 家采用各自 2025 年报，方便在同一期间核对。年度、半年度、第三季度单季及前三季度累计分别展示。单季数据不能与所属累计期间再相加。
- **几条容易读错的表。** [雷曼第 25 页](https://static.cninfo.com.cn/finalpage/2026-04-29/1225238266.PDF#page=25)和下一页才构成完整的分产品表。[京东方第 19 页](https://static.cninfo.com.cn/finalpage/2026-04-01/1225068510.PDF#page=19)保留负的其他及抵销。[视源第 30 页](https://static.cninfo.com.cn/finalpage/2026-03-25/1225029186.PDF#page=30)只加一级分类。魅视原表专用视听产品占比与按金额复算差 0.01 个百分点，页面保留原表并注明。
- 收入按报告原币种人民币记录。分项默认单位为元，另有 `segmentUnit` 时据此计算。占比默认用披露金额除以总营收，披露了四舍五入占比的直接引用。未摘录的同比留空。
- 已核报告保留披露日期、PDF 文件页序、哈希和来源。A 股以巨潮资讯网为主，部分报告使用东方财富公告镜像。股转系统的报告单独注明市场。缺少原表时不能推断上市状态、收入或业务有无。
- 运行时按 23 家 A 股发行人的代码及证券简称匹配新浪财经公告列表，股转材料请到[全国股转系统](https://www.neeq.com.cn/disclosure/announcement.html)按代码和日期核对。新公告进入候选，没有核原表前不会变成收入数据。

### 三个能防止误读的复算

- 卡莱特 2026 年上半年视频处理设备销售收入同比增长 5.66%，占公司收入的比例却从 44.23% 降为 40.23%。同一家公司，金额和占比可以往相反方向走。对照[2025 年中报第 13 页](https://static.cninfo.com.cn/finalpage/2025-08-15/1224485939.PDF#page=13)与[2026 年中报第 14 页](https://static.cninfo.com.cn/finalpage/2026-08-15/1225475535.PDF#page=14)。
- 洲明 2026 中报的智慧显示收入在两处相同，但[第 27 页](https://static.cninfo.com.cn/finalpage/2026-08-24/1225490880.PDF#page=27)列出的同比为 −4.09%，[第 28 页](https://static.cninfo.com.cn/finalpage/2026-08-24/1225490880.PDF#page=28)列为 −3.54%。[上年同期第 30 页](https://static.cninfo.com.cn/finalpage/2025-08-19/1224503778.pdf#page=30)同名金额可以复算后者。两个数都保留，避免猜测差异原因。
- [利亚德 2025 年报第 47 页](https://static.cninfo.com.cn/finalpage/2026-04-16/1225108297.PDF#page=47)“其他”这一行的上年占比是 0.35%，本期同比为 −27.57%。早期页面曾误录为 0.35%，现已修正。构建时会对同口径、按元披露的可比金额与同比交叉核算，不能匹配时终止发布。只有约数的表保留披露值。

## 为什么这样组织

[AIHOT](https://github.com/KKKKhazix/AIHOT) 提供了按行业换信源、筛选和日报的思路。公司研究还要让读者从动态找到稳定的业务位置。[Backstage 的系统模型](https://backstage.io/docs/features/software-catalog/system-model/)提供了把相关组件按系统组织的参照。在这里用公司、业务、产品族、型号与版本，其中同一个产品可以关联多个功能。对照表中的一列来自一家公司的资料，行是编辑采用的共同问题。

[Wikidata 的限定条件](https://www.wikidata.org/wiki/Help:Qualifiers)与[来源说明](https://www.wikidata.org/wiki/Help:Sources)有助于给一条判断附上时间、适用条件和证据。比如“支持 10G”要说明哪一段接口，支持哪种帧率与位深。现阶段用版本化 JSON 与构建检查维护这些关系，静态托管即可运行。批量财报确实有必要重建复杂表格时，可用 [Docling](https://github.com/docling-project/docling) 做对照实验，先以人工核过的原表检验错位率。

## 把图谱用于项目演示

[坐席和上墙的对照工具](https://weichenhk.github.io/LEDHOT/?view=topics&desk=av)把三份公开资料映射到五项任务，保留各产品的原文入口。可勾选实际需要的动作，下载 Markdown 核对单。工具不提交项目数据，也不以功能条数给厂商排名。

## 目录变化能说明什么

一条真实记录是 Kommander 云控 2.13.426。凯视达下载表的标注日为 12 月 15 日。[12 月 26 日较早的独立站目录](https://github.com/weichenhk/LEDHOT/blob/99593006673f1c276d6f76b2887ea0557d5e85dc/catalog.json#L524-L532)与[随后记录](https://github.com/weichenhk/LEDHOT/blob/a1505b371617bc8692703c92010bf6f5718982d7/catalog.json#L532-L540)出现了差异。后一次列表多出云控的同版号，T0 国事版当时没有显示。页面记录首次观察时间，同时提示同一公司、同一产品线的同版号早已出现。不能据此证明两处安装包完全相同，也不能由某项暂时消失推断已停售。

## 怎样贡献

在 [industry.json](../data/atlas/industry.json) 按公司补充名称、别名、产品与证据。需要多组产品、服务对象和交付说明时可使用 [profiles.json](../data/atlas/profiles.json) 中的详细结构。两个文件使用同一套公司 ID，每家公司只在一处登记。在 [reports.json](../data/atlas/reports.json) 维护发行主体、期间、页码、原件哈希和收入原表，在 [relationships.json](../data/atlas/relationships.json) 核对品牌、子公司和合作主体，在 [changes.json](../data/atlas/changes.json) 写出原状、变化、影响、尚待核实的问题和来源。优先提供厂商、交易所或原始报告的公开 HTTPS 地址。不要提交客户工程、公众号登录参数、订阅读者数据、完整报告或私有稿件。

`python -m unittest discover -s tests -v` 检查业务线、跨表映射、页码、期间、合计与证据归属。`python tools/browser_check.py --widths 1440 390` 实测筛选、订阅、跳转、来源和文章材料。贡献前按[项目说明](../README.md)先执行一次构建。
