# 学校大屏案例页

第一页写伊利诺伊州 Champaign 学区 2023 年的球场大屏。读者是第一次替学校做预算的美国人。

- `champaign.json` 放金额、付款和来源网址，`page.html` 是页面，`site.json` 放站名。域名定下后改 `name`，要公开时才把 `public` 改成 `true`，草稿条和 noindex 会一起消失。
- 生成页面：`python -m cases.build`，结果在 `outputs/cases/champaign/index.html`，单个文件，可直接打开。
- 检查：`python -m unittest tests.test_cases`。核对分项加总、付款加总和链接。
- **这个目录不进公开站。** `ledhot.build` 不读它，发布流水线也不因它触发。要上线得另外接入，由站主决定。
- 原件只放链接，不转存。改数字前先打开原件，区分报价、批准金额和实付。
- 字体 Barlow Condensed 按 [OFL](OFL.txt) 使用。
