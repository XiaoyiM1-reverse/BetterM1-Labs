# BOOT 固件 USB 模式：控制器寄存器与 hostcomm 协议

## 范围

本文摘要官方 **BOOT 固件**（USB 设备 `296b:0001`）的 USB 模式证据：描述符与端点、USB 控制器寄存器窗口、事件 `0x12` 触发、hostcomm 帧格式、7 步升级与写入分区。**不是 MAIN 固件的 USB 栈**，也不是 SDK 的 USB DCD 规格（见 [USB_DCD](https://github.com/XiaoyiM1-reverse/BetterM1-SDK/blob/main/docs/USB_DCD.md) 与 [M1_USB_PHY](https://github.com/XiaoyiM1-reverse/BetterM1-SDK/blob/main/docs/M1_USB_PHY.md)）。

- 【实测】真机观察（小蚁 M1，Linux 主机）
- 【资料】`BOOT.BIN` 静态反汇编（逐字节/逐指令复核）
- 完整证据链、脚本与原始笔记：[yim1-m1-repro `rescue/`](https://github.com/XiaoyiM1-reverse/yim1-m1-repro/tree/main/rescue)

## 1　设备与端点【实测+资料】

| 项 | 值 |
|---|---|
| VID:PID | `0x296b:0x0001`（字面量 `0x1e11c` = `0x0001296b`） |
| 产品串 | `XACTI DSC (for BOOT)`；版本查询应答 `"Ver-BOOTa\0"`（`0x29e90`） |
| 速度 | High Speed（480） |
| 接口 | FF/FF/FF，`bNumEndpoints=2` |
| 端点 | EP `0x01` Bulk OUT（512 B）、EP `0x82` Bulk IN（512 B）；描述符模板另有 EP `0x83`（中断 IN 64 B）但不进配置描述符，**主机不要寻址 `0x83`** |
| 驱动 | Linux 无内核驱动绑定；libusb 直接 claim 接口 0 |

- 端点描述符模板 `0x347bc`（EP1/EP2/EP3）；`wMaxPacketSize` 运行时按 `[0x21000100]` bit6 重写（`0x22bc0`；1→512，0→64）。
- `bcdDevice=0xf8b0` 来自未初始化栈字，是否每次稳定未测。
- 控制请求：class 请求 stall；vendor 仅 `0xB0` 被接受但是空操作。

## 2　USB 控制器寄存器【资料】

寄存器偏移与位域以 SDK [FOTG210](https://github.com/XiaoyiM1-reverse/BetterM1-SDK/blob/main/docs/M1_FOTG210.md)、[USB 板级准备](https://github.com/XiaoyiM1-reverse/BetterM1-SDK/blob/main/docs/M1_USB_BOARD.md) 与 [HAL](https://github.com/XiaoyiM1-reverse/BetterM1-SDK/blob/main/docs/M1_USB_HAL.md) 为准，本文不重复。BOOT 固件侧只补充三点：

- `0x21000100` bit6 决定端点 `wMaxPacketSize`（1→512，0→64）；真机枚举为 512。【实测+资料】
- `0x21000120` 是事件轮询取址的字面量基址，读 `+0x28` 即 `0x21000148`。【资料】
- `0x21000148` 在 BOOT 固件里只读不写：端点传输完成由硬件置位其低 8 位，事件轮询 `0x22e3c` 在 `0x22f08` 读到非零即返回事件 `0x12`。这与 SDK 记录的“FIFO 状态（每端点 OUT 就绪/短包与 IN 条件）”方向一致，但每端点 OUT/IN 位语义仍未确认。【实测+资料】

其余未确认项（`0x21000144`/`0x2100014c` 的抢占、EP0 枚举流量是否置位 `0x21000148`、该窗口与 MAIN 固件 USB 栈的关系）见上列 SDK 文档与各节末。

## 3　事件 0x12 与 hostcomm 会话【实测+资料】

- 向 EP `0x01` 整包发一帧（≥4 字节）→ 硬件置位 `0x21000148` 低 8 位 → 事件轮询 `0x22e3c` 返回 `0x12` → 唯一调用点 `0x1e1b8 bl 0x1ddf4` 进入 hostcomm 会话。无需唤醒序列、控制请求或魔法字节。
- 帧必须**一次 write 写出**（拆成两次会回裸 `0x11`）；不要发 `0x00`/`0xFF` 轮询字节、class 控制请求、ZLP。
- 主机→设备：`1B 43 <u16 L LE> <payload> <u16 sum16 LE>`（总长 L+6；`payload[0]`=cmd、`payload[1]`=tag/子命令；`sum16` 设备读入不校验；L ≤ `0x8000`）。
- 设备→主机：`03 <seq> <u16 L LE> <payload> <u16 sum16 LE>`。
- 应答帧后主机向 EP `0x01` 补发 1 字节 `0x06` 结束会话；下一条命令作为新的 bulk OUT 包重新触发 `0x12`。
- 裸字节：`0x06` ACK、`0x15` 重试（同一帧最多 6 次）、`0x11` 命令错误、`0x18` 数据/状态错误。
- 只读命令：cmd 4/`0x1A` → `"Ver-BOOTa\0"`；cmd 1/`0x12` → u32 1。

## 4　7 步升级与写入分区【实测+资料】

1. 只读探针 cmd 4/`0x1A`（`Ver-BOOTa\0`）
2. 解锁 cmd 0/`0x20` + 魔数 `0x0FEDBEBE`（写 RAM `0xC0107B44`）
3. 回读 cmd 1/`0x20` 确认
4. 首包 cmd 3/`0x1D` + 官方包前 `0x4000` 字节（写 RAM `0x4554500C`）
5. `0x02` 续包 ×713（`seq` 递增回绕至 `0xC8`）
6. `0x03` 末包（`seq=0xC9`，末尾 6,656 B）→ `CheckFirm(1)` → `TransFirm(1)`（**不可逆**）
7. 设备断开 USB / 进 `0xd354` 死循环；手动断电重启

- 写入分区：仅 **MAIN**（cmd `0x69` → PTBL area 5）与条件性 **PTBL**；ND1 与 IPL 打印 `SKIP!` 不写；不写 BOOT（cmd `0x66`）/ IPL（cmd `0x64`）。
- host 命令没有读 NAND 命令，主机无法回读校验。
- 未确认：写入中途断电/失败的恢复行为；EP0 枚举流量是否置位 `0x21000148`；`bcdDevice` 稳定性。

## 5　与 SDK USB 文档的关系

- SDK [USB_DCD](https://github.com/XiaoyiM1-reverse/BetterM1-SDK/blob/main/docs/USB_DCD.md) 的“窗口基址、访问宽度、复位值、IP 修订和状态清除方式均待确认”：本文的 `0x2100xxxx` 是 BOOT 固件里 USB 控制器实际使用的寄存器（候选窗口 `0x21000000`），不是 IP 规格证明。
- SDK [M1_USB_PHY](https://github.com/XiaoyiM1-reverse/BetterM1-SDK/blob/main/docs/M1_USB_PHY.md) 没有寄存器地址；本文不涉及 PHY。
- 真机证据与原始笔记：[yim1-m1-repro `rescue/`](https://github.com/XiaoyiM1-reverse/yim1-m1-repro/tree/main/rescue)。
