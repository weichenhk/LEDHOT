# Video Wall Scout（videowallscout.com）

给第一次替学校买大屏的美国人看的小站，和 LEDHOT 主站分开。`ledhot.build` 不读这个目录，发布流水线也不因它触发，所以合并到 `main` 不会让任何页面上线。

## 文件

- `site.py` 生成整站，页面清单、网址和标题在里面的 `PAGES`。`base.html` 是共用的页头页脚，`style.css` 是共用样式。
- `champaign.html/.json` 造价案例，`free-boards.html/.json` 免费送屏（算法在 `free_boards.py`），`tariffs.html` 关税费，`home.html` 首页，`about.html` 核对方法和联系方式。
- `site.json` 放站名、域名、邮箱和统计代码。`public` 现在是 `false`，生成的页面带草稿条和 noindex。
- 颜色和字体只在 `style.css` 开头那一段变量里改，页面和插图都用变量名。`brand/` 是标志和图标。标题、表格用 Libre Franklin，正文用 Source Serif 4，都按 [OFL](OFL.txt) 使用。阴影只给原件、计算器和可复制的文字，其余靠细线。
- `worker/` 是 Cloudflare Worker：网页由生成命令打包进 `files.js`（不进仓库），它负责发页面、把 www 跳到根域名、记录复制次数。只存日期、页面、按钮和国家。

## 命令

- 草稿：`python -m cases.site`，结果在 `outputs/site/`，打开 `index.html` 就能点。
- 公开版：`python -m cases.site --public`。没填邮箱会直接报错。
- 检查：`python -m unittest tests.test_cases tests.test_free_boards tests.test_site`
- 本机试 Worker：先生成公开版，再到 `cases/worker/` 运行 `wrangler d1 execute videowallscout --local --file schema.sql` 和 `wrangler dev`。

## 发布

2027-01-01 首次上线。合并到 `main` 不会自动发布，要手动：

1. `python -m cases.site --public`（`site.json` 里的 `public` 一直留 `false`，草稿才是默认）。
2. 在 `cases/worker/` 运行 `wrangler deploy`。域名、数据库和限流都在 `wrangler.jsonc` 里。
3. 打开线上页面看一遍。第一次打开时在网址后加 `#skip`，这个浏览器以后的复制就不计数。

改关税费页时重开来源，并更新“Last checked”日期。

## 改内容

- 原件只放链接，不转存。例外是首页那张比价表截图 `brand/champaign-bid-sheet.png`，只截一张表，上方写明出处并链到原件。改数字前先打开原件，分清报价、批准金额和实付。
- 免费送屏页里 `sums:start` 和 `sums:end` 之间的算法由测试核对，别删这两个标记。
- 关税费页的提醒必须紧挨在邮件上方，三段引文是原文。
