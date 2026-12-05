# 维护与部署交接

## 数据边界

静态演示属于 `public/`，其数据完全模拟。生成的研究页面及日期快照写到 Git 工作树之外。真实历史用不同成交日期的快照保存，同日重复拉取不冒充新一天。分组没有足够成交数据或对照发行人就不排名。样本来自 [Kilambi Bond Watch](https://news.kilambi.com/leverage/bond-watch/)，不是 FINRA 全市场数据授权。追加历史或换来源时先确认数据覆盖、使用和再分发条款。

## GitHub Actions：建议结构（尚未启用）

1. 公开仓库内只跑模拟数据和单元测试；不要上传真实产物、打印明细，或直接把公开仓库的工作流挂到保存私人数据及凭据的服务器上。
2. 私人研究如需 GitHub Actions，另建私有自动化仓库，用 GitHub 托管 runner，默认分支设置 `schedule` 和手动入口。收市后避开整点运行，按来源实际成交日期去重。令牌仅给必要权限，作为 Actions Secret，不进代码。运行日志只记录状态；长期历史保存在受限存储中，不靠 runner 临时磁盘或 Git。
3. 仅给本人用时，也可直接在私有服务器上运行；如果服务器会休眠，先用外部调度唤醒。不要把它当成公开仓库的自托管 runner。
4. 对外页面以后只发许可允许的汇总指标，或继续用模拟数据。先确认是否可对外展示逐券值，再接生产发布，不因为可免费查看就自动发布。

参见 [Actions 定时事件](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) 与 [GitHub 安全建议](https://docs.github.com/en/actions/reference/security/secure-use)。

## Cloudflare Pages（尚未部署）

若以后获准上线模拟版，新建独立 Pages 项目、连接本 GitHub 仓库，不修改任何其他站点。生产分支 `main`，框架 None，构建命令留空，输出 `public`；不要从仓库根或研究目录发布。流程见 [Cloudflare Pages Git 集成](https://developers.cloudflare.com/pages/get-started/git-integration/)。

## 可选：Cloudflare R2

现阶段用私有持久盘即可。若日后由 Actions 多次运行且需要跨机器保留快照，可以用私有 R2 当对象存储：不同日期分别写入、失败不覆盖最新成功版本，限定令牌到该桶，不开公开网址。R2 不是定时器，也不是公开页面；网页不应持有 R2 读写密钥。见 [R2 文档](https://developers.cloudflare.com/r2/buckets/public-buckets/)。
