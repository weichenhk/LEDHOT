# 英文实务简报 · 独立服务

**默认关闭。** 静态站提供样刊、RSS、公开纠错及本地计算。邮件入口只在独立域名和下面的验收完成后开启。没有自动群发、联系人导入、跨品牌订阅或上传读者项目数据。不要把 Worker 与只允许静态文件的镜像部署混用。

## 本地回归

在仓库根目录使用 Node.js 24 和锁文件执行 `npm ci --ignore-scripts --no-audit --no-fund` 与 `node --test newsletter/test.mjs`。Windows 可用 npm.cmd。测试使用 Miniflare、临时 D1 与模拟的出站服务，不需要密钥。覆盖两次提交、确认码过期及重放、并发、限流、旧联系人、退订与 API 失败。模拟契约参考 [Resend 官方 OpenAPI](https://github.com/resend/resend-openapi) 和 [D1](https://developers.cloudflare.com/d1/worker-api/d1-database/)，不能替代实发。

## 开通前

1. 确认站点 HTTPS 主机、收信、发件人、可公开身份与邮寄地址、运营地区、处理与保留期限和真实隐私页面。核实该域可将 `/field-notes/*` 单独路由到 Worker，其他路径继续走现有主站。包括镜像在内，订阅链接始终指向主站的绝对地址。把 `hello@主站主机名` 的收件、回信、SPF、DKIM 和 DMARC 测完。若使用 www 主机或不同回信地址，先改静态页联系地址生成逻辑，避免列出无人接收的邮箱。
2. 核对 Resend 团队的域名与事务邮件余额。创建仅用于 LEDHOT 的 Segment 和默认 **Opt-out** 的 Topic。核实团队其他广播全部按各自分组隔离，尤其不能给全部联系人发其他产品的消息。不能保证隔离时先停，另评估独立团队。验证没有全局退订者被重新订阅。确认服务商未开启打开和点击跟踪。
3. 独立 D1 执行 [schema.sql](schema.sql)。将 [wrangler.example.jsonc](wrangler.example.jsonc) 复制为同目录已忽略的 wrangler.jsonc。填入 D1 标识、受控的 Worker 路由、ORIGIN（HTTPS 无尾斜线）、FROM、REPLY_TO、OPERATOR、ADDRESS、同源 PRIVACY_URL、SEGMENT、TOPIC。保留 workers.dev 和预览关闭。NOTICE 对应同意文案版本，改文案时同步修改服务端及测试。核对实际 D1 区域与部署方案。业务日志仅保留固定异常事件，避免记录含邮箱的 API 路径，关闭调用日志与跟踪。不得上传实际配置、日志、数据库、名单或密钥。
4. 通过服务端 secret 绑定 SEND_KEY（仅目标域的发送权限）、CONTACT_KEY（满足联系人操作的最小权限，可能需要完全访问）、DIGEST_KEY（独立随机密钥，至少 32 字节）、PILOT_EMAILS（小写测试邮箱，逗号分隔）。确认无浏览器、仓库、静态构建或第三方脚本读取权限。未批准前不要创建资源、部署、授权密钥或发信。
5. 先用 MODE=pilot 和自有测试邮箱走完整流程，确认所有 GET 都不会订阅。报名仅发[确认码](https://resend.com/docs/api-reference/emails/send-email)，20 分钟内主动 POST 才加入。每个邮箱 5 分钟最多一次、滚动 24 小时最多三次，每个来源地址每小时五次，站点滚动 24 小时共 40 次，含失败请求。根据共享配额调低。不以此承诺防止所有滥用，公开前核实外围速率限制与错误告警。
6. [全局联系人](https://resend.com/docs/dashboard/contacts/introduction)存在时先核查全局退订，再确认分组成员关系，只更新本站主题。超过首批 100 个分组且未查到归属时停止。D1 只留带密钥摘要、时间、状态、同意版本。请求数据在下次报名时清理超过一天的行，停用时另清理。consents 是最近确认的证据，不能充当有效收件名单。解绑、删除及停用时按批准的保留规则清理 D1 与服务商记录，保留必要的退订抑制。API 和 D1 之间没有跨系统事务，失败或超时要核对两端再发刊，尤其关注 in_progress 和 failed。切换摘要密钥前先规划历史记录的检索和清理。

## 发刊和停用

- 用 Resend [Broadcasts](https://resend.com/guides/email/send-newsletter-from-your-own-domain) 选定上述 Segment 和 Topic。页脚带真实主体、地址、订阅原因及 `{{{RESEND_UNSUBSCRIBE_URL}}}`。核对退订头、正文退订、投诉与硬退信抑制，确认退出后再次发送不会送达。先用自有地址验证结果，确认实际收件范围后才可按授权发送。
- 所有条件满足后，切换 MODE=open，验证独立页面，再把静态站变量 LEDHOT_NEWSLETTER 设为 enabled 并重建。项目子路径和离线构建不开放报名。其他情况保留空值。每月最多两期，发送内容按期审核。
- 异常时先停止广播、关闭 Worker 报名，将静态站变量清空后重建，保留已有邮件中的退订和删除途径。代码回退不用撤销退订状态。
