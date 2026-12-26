# LEDHOT

**一个能把 LED 新品、技术和产业报道放在一起读的开源资讯站。** 每条消息都能回到发布方。同一件事的多篇报道可以一起查阅。

[浏览网站](https://weichenhk.github.io/LEDHOT/) · [每日简报](https://weichenhk.github.io/LEDHOT/?view=daily) · [资讯 RSS](https://weichenhk.github.io/LEDHOT/feed.xml) · [简报 RSS](https://weichenhk.github.io/LEDHOT/daily.xml) · [公开 JSON](https://weichenhk.github.io/LEDHOT/api/v1.json)

[![LEDHOT 首页预览](docs/home.png)](https://weichenhk.github.io/LEDHOT/)

## 怎么读

- **找新品和技术**。按分类、话题、日期范围、来源及原文语言筛选。按 `/` 搜索公司、产品型号或技术名。搜索结果和筛选条件可以通过网址分享。
- **看同一件事的不同报道**。点击标题可查看各篇原题、日期、媒体或厂商标识及原文链接。多源热点按出版方计数，同一出版方的中英文站只算一家。多篇报道也可能引用同一份厂商材料。
- **每天花几分钟**。[每日简报](https://weichenhk.github.io/LEDHOT/?view=daily) 按北京时间分组，每个有报道的日期选最多 8 条。没有消息的日期不编稿。也可以直接复制简报或在 RSS 阅读器中订阅。
- **保存和核对**。书签只保存在当前浏览器，保留收藏时的报道链接。清除站点数据将移除书签。需要长期引用时请保留原始报道地址。

## 消息从哪来

首批接入 LED在线、行家说 Display、半导体照明网、MicroLED-Info、LED professional、LEDinside、晶台、日亚化学、Cree LED、洲明科技和诺瓦星云。[信源库](https://weichenhk.github.io/LEDHOT/?view=sources) 显示每个来源的最近读取结果与收录量。来源可用并不代表近期一定有符合条件的报道。

[采集器](ledhot/collect.py) 只访问[注册表](ledhot/sources.py)中的公开 RSS、列表及 robots.txt，保留标题、日期、来源和链接。正文与原站图片不入库。日期来自源站，只有日期的记录不会补造发布时间。每两小时尝试一次，实际执行可能因 GitHub 排队或上游网络而延后。

[筛选规则](ledhot/editor.py) 覆盖显示屏、Micro LED、Mini LED、驱动控制、芯片封装、照明、车载、近眼显示与光通信。规则会排除纯 OLED 和常见活动宣传。相近标题可自动归组。[编辑补充](data/notes.json) 用来提供跨语言对应、中文标题、重点摘要及延伸出处。未补充的报道保留原题，自动分类和归组可能有误。初版没有付费模型依赖。

[了解排序、数据结构、部署与故障恢复](docs/operations.md) · [推荐来源或纠错](https://github.com/weichenhk/LEDHOT/issues/new/choose)

## 本地运行

使用 Python 3.13。以下命令从项目根目录执行。

```sh
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell 可直接用 .venv\Scripts\python.exe 替代下面的 python
python -m pip install --only-binary=:all: -r requirements.txt
python -m unittest discover -s tests -v
python -m ledhot.build
python tools/check_site.py
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

打开 [localhost:8000](http://localhost:8000/)。首次构建需要联网读取来源，成功后可以用 `python -m ledhot.build --offline` 根据本机缓存预览。网页无需 Node 构建、数据库或 API 密钥。

## 部署与参与

1. Fork 本仓库，保持默认分支为 `main`。在仓库 **Settings → Pages → Source** 选择 **GitHub Actions**。
2. 在 **Actions** 中启用工作流，手动运行 **Publish LEDHOT**。公开项目使用标准 Linux runner，部署到对应的 GitHub Pages 项目地址。独立域名需要另行配置 `SITE_URL`。
3. 成功后检查 **build、deploy、archive** 三个任务，再用 `python tools/check_site.py --url https://你的账号.github.io/仓库名/` 验证。Fork 后需检查定时触发是否已启用。

贡献入口见 [CONTRIBUTING.md](CONTRIBUTING.md)。新增一个来源时，请带上真实的公开入口、可核对的日期和可离线复跑的解析测试。

## 致谢与许可

产品灵感来自[数字生命卡兹克的 AIHOT](https://github.com/KKKKhazix/AIHOT)。LEDHOT 独立实现了面向 LED 的静态采集、归组、简报和阅读界面，未引入其代码、标识或运营数据。

本仓库的原创代码采用 [MIT 许可](LICENSE)。第三方报道标题、原文、商标及相关权利各归原权利人所有。索引仅供发现和查阅，阅读完整内容请前往发布方网站。
