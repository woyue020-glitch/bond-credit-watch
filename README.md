# 美元公司债信用利差观察

公开代码与静态演示。这个项目用评级、剩余期限和发行人分组观察样本内的公司债利差，不是全市场排名或违约预测。

- `public/index.html`：可直接用浏览器打开，只有 6 条模拟记录。
- `research/`：候选提取、筛选、发行人信号及私有图板生成脚本。不会向 GitHub 写入真实数据。
- `scripts/check_public.py`：检查静态发布目录只含模拟数据。
- [交接与自动更新说明](HANDOFF.md)

## 检查与运行

在 Linux 上使用 Python 3.10+，无需安装第三方依赖。默认将真实输出写到仓库相邻的私有目录，也可用 `BOND_CREDIT_PRIVATE_DIR` 指定仓库以外的位置。

```sh
python3 scripts/check_public.py
(cd research && python3 -m unittest -q)
BOND_CREDIT_PRIVATE_DIR="$HOME/bond-credit-private/refresh" python3 research/refresh.py
```

最后一条只在允许访问所列第三方来源、且仅作私人研究时运行。公开可查不等于许可再分发。不要将真实成交、快照、图表或凭据提交到本仓库。
