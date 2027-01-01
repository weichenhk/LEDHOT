# 信源能不能用，按什么判断

2026-12-28 为准备商用，网站先后停了 15 个来源，另有 5 个只显示主题标签、不显示原题。当时的提交只写了“限制公开资料的再使用”，没有逐个写原因。2027-01-01 网站改回个人开源项目，不卖东西、不接广告，于是逐个重查了条款和 robots.txt。

**只做三件事**：显示原标题、写自己的一句话、链到原文。不转载正文和图片。网站是公开的，所以“个人使用”不等于“可以随便公开”，条款写明要书面同意的仍然不用。

## 已恢复

| 来源 | 之前 | 依据 |
|---|---|---|
| 行家说 Display | 停止采集 | robots 允许全部访问，没有找到使用条款页，也没有找到禁止引用标题和链接的说明 |
| LED professional | 停止采集 | robots 允许，提供公开 RSS，[条款](https://led-professional.com/terms)没有禁止引用标题和链接 |
| MicroLED-Info | 只显示标签 | 提供公开 RSS，没有找到使用条款页 |
| 半导体照明网 | 只显示标签 | [版权页](https://www.china-led.net/about/copyright.html)允许个人网站转载并注明来源，媒体和商业网站才要先征得同意 |
| Inavate | 只显示标签 | [条款](https://www.imlgrouponthenet.net/terms/IML_Group_Website_Terms_and_Conditions_2021.pdf)禁止商业用途的复制，允许附条件的链接 |

网站以后若重新商用，后两家要先停，再重新核对其他来源。

## 没有恢复

| 来源 | 依据 | 怎么看到它们的消息 |
|---|---|---|
| LED在线、LEDinside | [条款](https://www.ledinside.cn/service/terms.html)写明未经书面同意，任何部分不能复制、散布或公开发表 | 直接看原站或用 RSS 阅读器订阅 |
| OFweek 显示网 | 页脚写明文字未经许可不得复制 | 直接看原站 |
| 中国数字视听网 | [版权页](https://www.itavcn.cn/contact/copyright.html)不许收集、组合站内内容，与 robots 里允许搜索索引的说法不一致，按严的算 | 直接看原站 |
| 洲明科技、洲明中文站 | [条款](https://cn.unilumin.com/terms-of-use)连链接也要书面许可 | 公告仍从新浪财经收录 |
| Planar | [条款](https://www.planar.com/legal/)不许深层链接 | Inavate 和利亚德欧洲站常有同一条消息 |
| 东方财富 · 新三板公告 | [声明](https://about.eastmoney.com/home/disclaimer)不许未经同意建立链接 | 全国股转系统按代码 874660 检索 |
| Cree LED | 条款写明使用站内内容要先得到书面许可 | LED professional 会报道它的新品 |
| 摩西尔 | [声明](https://www.mooncell.com.cn/faw/)不许在网络上复制或公布 | 直接看原站 |
| Avicena | [条款](https://avicena.tech/website-terms-of-use/)只许个人查看，不许公开展示 | MicroLED-Info 会报道 |
| 聚积科技 | [条款](https://www.mblock.com.tw/zh-tw/TermsOfUse)允许链接，不许复制内容 | 直接看原站 |
| Dicolor 海外站 | robots 禁止抓取订阅源 | 深德彩中文站一直在收录 |

Brompton、利亚德欧洲站和 PMA Research 继续只显示编辑写的标题或主题标签。

条款可能会变。改动来源时先看对方当天的条款和 robots.txt，再改 [publication.py](../ledhot/publication.py) 和本页。收到撤下请求就停。
