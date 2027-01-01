# MAIN 监督证据判定表（仅主机）

从固件仓库执行 `python -B tests/supervision/test_supervision.py -v`。仅需 Python 3.8+ 标准库和并列的 BetterM1-SDK 源码；其他位置用 `BETTERM1_SDK_DIR` 指向 SDK 根目录。无下载、目标代码执行、硬件访问或部署路径。测试通过表示判定规则符合预期，**当前结论仍为阻断**。

固件锁定 SDK `5a34f5dddcf6dd92bf208eed493ea90259cbea55` 与核对时本地 `03ce26574e1867f86abd6e9ac365692289c7e117` 的 `bsp/include/bsp/m1_watchdog.h`、`bsp/watchdog/m1_watchdog.c` 两个 Git blob 分别相同。测试对上述文件统一换行后校验 SHA-256；缺文件或有变化即失败，需复核语义。此检查不是对链接产物或运行行为的验证。

| 观察或缺口 | 离线结论 |
|---|---|
| 当前 `m1_wdt_get_status()` 返回 `capabilities=valid=0`、`M1_RESET_UNKNOWN` | 未知；零填充不代表停止、到期或芯片无 WDT。`SERVICE` 只是能力位，无维护接口 |
| 未确认唯一维护方、交接时点或交接后的责任 | 阻断；不假定宿主继续维护，也不推定 MAIN 接管 |
| 未确认独立 WDT 时钟来源、尺度、运行状态及所测阶段连续性 | 阻断；Timer 5、主循环轮次、IRQ 或通道 4 名义 500 ms 回调均不能代替 |
| 未确认维护窗口、计数语义、最坏延迟或超时边界 | 阻断；仅合成倒计数采用 `elapsed = timeout - remaining`，要求 `[elapsed, elapsed + worst_delay]` 完全落入 `[opens, closes)`，到达截止即失败 |
| 失联、停滞、异常、模型到期或旧报告，没有独立新启动记录 | `UNPROVEN`，未证实重启；模型到期不会产生复位证据 |
| 已独立确认新启动，但原因非本次、无能力位或有效位、枚举未知 | `UNKNOWN`，已重启但原因未知；阻断 |
| 独立新启动且本次原因有效、有能力支持 | 仅 `M1_RESET_WATCHDOG` 判 `WDT`，其他已知原因判 `OTHER`；原因明确不替代责任、时钟、窗口检查 |
| 全部条件成立，运行状态与计数有效，具备维护能力 | 仅合成正例 `evidence_complete=True`，无硬件放行含义 |

依据 SDK `docs/M1_WATCHDOG.md` 和 `docs/MAIN_TIME_RESET.md`。确认标志是外部审阅结论，不由测试从症状推断。合成数值不是板级参数。测试不加入固件构建，目标 Flash/RAM 增量为零；未测板级功耗或时间。
