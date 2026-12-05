# 维护与部署交接

## 数据边界

静态演示属于 `public/`，其数据完全模拟。生成的研究页面及日期快照写到 Git 工作树之外。真实历史用不同成交日期的快照保存，同日重复拉取不冒充新一天。分组没有足够成交数据或对照发行人就不排名。样本来自 [Kilambi Bond Watch](https://news.kilambi.com/leverage/bond-watch/)，不是 FINRA 全市场数据授权。追加历史或换来源时先确认数据覆盖、使用和再分发条款。

## GitHub Actions：私有更新已启用

1. 公开仓库内只跑模拟数据和单元测试；不要上传真实产物、打印明细，或直接把公开仓库的工作流挂到保存私人数据及凭据的服务器上。
2. 独立的私有自动化已启用：GitHub 托管 runner 支持手动运行及收市后调度；按来源成交日期去重，失败不覆盖前一份有效快照。首批数据已写入私有 R2 并读回核对。R2 凭据仅存于私有工作流的 Secrets，日志不输出逐券数据。
3. 仅给本人用时，也可直接在私有服务器上运行；如果服务器会休眠，先用外部调度唤醒。不要把它当成公开仓库的自托管 runner。
4. 正式网页应展示真实数据，模拟页仅测试。第一版建议通过登录控制访问，由服务端读取私有 R2。如果要开放给所有访客，先确认获准对外发布的指标和逐券数据口径。

参见 [Actions 定时事件](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) 与 [GitHub 安全建议](https://docs.github.com/en/actions/reference/security/secure-use)。

## Cloudflare Pages（尚未部署）

正式网页尚未部署。新建独立项目，不改现有站点；静态前端可以从 `main` 的 `public` 部署，但不能把模拟页当作上线成品。真实数据页另接服务器端读取与访问控制，部署前分别验证登录和未登录的行为。流程见 [Cloudflare Pages Git 集成](https://developers.cloudflare.com/pages/get-started/git-integration/)。

## 私有存储：Cloudflare R2

私有 R2 已用于定时快照；InstaBox 继续保存现有私有历史。R2 是存储，不是定时器，也不是公开页面；浏览器不持有 R2 读写密钥。见 [R2 文档](https://developers.cloudflare.com/r2/buckets/public-buckets/)。
