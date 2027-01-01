# 参与 LEDHOT

欢迎通过 [Issues](https://github.com/weichenhk/LEDHOT/issues/new/choose) 推荐信源、指出错误、请求撤下，或提交代码。只提交可公开分享的资料。没有 GitHub 账号，可以用[网站](https://weichenhk.github.io/LEDHOT/)每页最下面的留言框。

## 新增来源

1. 优先找厂商、研究机构、标准组织和行业媒体的公开 RSS，其次选包含稳定文章链接和发布日期的列表。核对站点规则、访问频率和日期时区。不要添加登录接口、私有资料或带令牌的网址。
2. 在 [ledhot/sources.py](ledhot/sources.py) 登记来源。多个频道属于同一出版方时设置相同的 `publisher`。需要新适配器时只解析标题、日期与链接，链接必须指向登记的 HTTPS 主机。现有通用实现会去掉查询参数，依靠参数标识文章的站点需要单独处理并测试。
3. 在 [tests/test_pipeline.py](tests/test_pipeline.py) 加入短小的自制样本，至少测试一个有效条目和一个反例。不要把源站正文或整页 HTML 提交进仓库。

## 更正标题、类别、关联报道

[编辑补充](data/notes.json) 中每组使用唯一的英文短 ID 和精确的原文链接。标题写清主体和动作，把产品阶段、预测和测试结果分开。摘要需要能从链接核对，数据相比较时写清测试条件。没有可靠根据时留空即可。原题保留在每篇报道的详情里。

将分类、筛选和相似度改动放在 [editor.py](ledhot/editor.py)。正例能收录之余，还需验证相似的无关报道不会误进来，例如同一厂商的 OLED 与 Micro LED、计划量产与量产交付、不同型号或像素尺寸的产品。

## 验证改动

```sh
python -m unittest discover -s tests -v
node --check web/app.js
python -m ledhot.build
python tools/check_site.py
```

可选的界面回归使用 Playwright。测试启动仅限本机的临时 HTTP 服务，不访问第三方原文。

```sh
python -m pip install playwright
python -m playwright install chromium
python tools/browser_check.py --widths 320 390 768 1024 1440
```

主页点阵视觉由 [tools/panels.js](tools/panels.js) 生成。如需改图，可以用 `python tools/render_art.py` 在安装了 Chromium 的开发环境中重新生成本地文件。构建和部署不依赖浏览器。

提交前检查 `git diff --cached`，说明改动解决的读者问题、验证方式及仍不确定的边界。
