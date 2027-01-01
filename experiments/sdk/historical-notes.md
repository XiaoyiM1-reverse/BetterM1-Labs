# SDK 历史测试说明（迁移前的路径，非当前构建步骤）
## bsp
| [`sd/model/`](sd/model/) | SD 控制器、窗口、DMA 状态及隔离初始化模型，不参与真机固件构建。 |
| [`usb/model/`](usb/model/) | 主机端控制器模型与故障注入，不参与交叉构建。 |
| [`cache/`](cache/README.md) | [ARM926 缓存维护](../docs/ARM926_CACHE.md)顺序验证，供主机测试使用。 |
## bsp/sd
| [`model/`](model/) | 主机测试用模型：控制器、访问窗口、DMA 状态和隔离初始化；不链接进正式库。 |
## bsp/usb
| `BetterM1::USBModel` | [模型与测试](model/) | 非交叉构建的模拟后端 |
## bsp/usb/board
检查无全局状态、无堆分配、无等待或外设操作。ARM926EJ-S、GCC 15.2.1、Release `-Os` 下检查对象 `.text` 96 B、`.data` 和 `.bss` 均 0 B；不含 USB 核心、栈和调用方。未测硬件时序与功耗。

## 4. 注入合同和测试

主机测试单独用 `m1_usb_model_io()` 生成 `m1_usb_io_t`。其字节偏移、32 位访问、W1C、事件、通道路由和完成标签只属于模拟合同。`simulation` 与 `exclusive` 是模型入口条件，不映射到上述证据。物理后端应单独定义访问与应答操作，不得把模拟偏移加到硬件基址。参见 [USB DCD 平台约束](../../../docs/USB_DCD.md)。

从本目录独立构建：

```sh
cmake -S . -B build-host -DBUILD_TESTING=ON
cmake --build build-host --config Release
ctest --test-dir build-host -C Release --output-on-failure
```

`usb_board` 遍历全部 1024 组证据与三种所有权，另测非法快照、清除方式未知或 W0C、非独占时初始化零写入，以及 W1C 模型连接、复位、断开。`usb_model` 检查控制器模型。交叉构建不编译主机模型及测试：
## bsp/memory
## 离线验证

从本目录运行。ARM 模型需要 GNU Arm Embedded 工具链和 Python Unicorn 2.1，使用与主机相同的检查集，在独立只读代码区和 4 KiB 栈上执行；不模拟板级缓存或 DMA。

```sh
cmake -S . -B build-host
cmake --build build-host --config Release
ctest --test-dir build-host -C Release --output-on-failure
python tests/arm_model.py build-arm
```
## middleware/tinyusb
## 验证与边界

在 SDK 根目录执行：

```sh
cmake -S . -B build/usb -DBETTERM1_TINYUSB=ON -DBUILD_TESTING=ON
cmake --build build/usb --config Release --target test_tinyusb_cdc
ctest --test-dir build/usb -C Release -R tinyusb_cdc --output-on-failure
```

[主机测试](test_tinyusb_cdc.c) 通过模型读写端点，覆盖分包描述符、STALL 恢复、配置与取消配置、线路编码、DTR/RTS、双向传输、背压、零长度包、挂起恢复、断开重连、超时和停止重试。MSVC 通过 [构建规则](msvc.cmake) 在构建树补齐编译器属性并省略三个已由 DCD 实现的弱函数默认值；其余默认回调在 MSVC 下是普通函数。GCC 直接编译上游源码。

ARM926EJ-S、GCC 15.2.1、Release `-Os` 下，以 `arm-none-eabi-size -t` 汇总 CDC、TinyUSB 和 USB 三个静态库的对象：text 16,484 B、data 32 B、bss 1,346 B。未计链接裁剪、对齐、调用栈和运行库，需提供 `memcpy`、`memset`。模型验证不覆盖 PHY、电源、真实中断时序、缓存一致性或操作系统串口驱动兼容性。
## middleware/elf
## 主机验证

从 BetterM1-SDK 根目录独立构建，使用默认原生编译器。省略 `YI_ELF_TEST_MAIN` 时仅运行合成用例。集成构建时，顶层在引入本目录前启用 CTest；交叉编译或 `BUILD_TESTING=OFF` 时只构建库。

```sh
cmake -S middleware/elf -B out/elf-host -DYI_ELF_TEST_MAIN=/absolute/path/to/MAIN.ELF
cmake --build out/elf-host --config Release
ctest --test-dir out/elf-host -C Release --output-on-failure
```

使用普通文件和固定 LBA 两条路径装载同一份真实 BetterM1-Firmware 构建，逐字节检查加载段、数据、BSS 和间隙哨兵。合成用例覆盖坏头、截断与整数边界、CRC 与 I/O 故障、文件偏移、地址别名、重叠与保留区域、ARM/Thumb 入口、RAM 不足及 LBA 跨扇区读取。
## middleware/fatfs/development
## Offline verification

From the SDK root, with an optional sibling loader checkout:

```sh
cmake -S middleware/fatfs/development -B build/devfs -DDEVFS_ONLINE_DIR=../YILoader/loader/online
cmake --build build/devfs --config Release --target test_devfs
ctest --test-dir build/devfs -C Release -V -R '^devfs$'
```

Omit the `-DDEVFS_ONLINE_DIR` argument for SDK-only tests. The 64 MiB virtual
card exercises actual FAT32 metadata and removal during read, write, sync and
the second rename, plus corruption of staged readback. It models loss of
unsynced sectors, not partial sector persistence. Optional protocol tests call
the actual request dispatcher directly, not a UART or USB device.

ARM926EJ-S GCC `-Os -marm -ffreestanding -fstack-usage`: DevFS object alone
3342 bytes text/rodata, 1128 B BSS including the 512 B copy buffer, largest
individual static frame 88 B (not cumulative). No heap. Append and verification
are synchronous and linear; published random access reopens and seeks each
time. Budget watchdog service and timeouts in the owning loop and backend
before deployment; board timing, stack high-water mark and power are unmeasured.
## middleware/fatfs/card_verify
ctest --test-dir build -C Release --output-on-failure

主机测试只在 SDK 内存虚拟盘上构造独立夹具（不是 CARD02 正式样本），然后切换为只读并记录写入、同步计数。检查非连续簇 4→9 的 513 字节逐字节结果、空文件、缺失、长度错误、取消和挂载读故障。验证阶段无新增写入或同步请求；不测试真实硬件或写入流程。
## services/log
## Verification and limits

Run hosted CTest cases `log` and `easylogger_ring` at both capacities. From
this directory run `python tests/check_nano.py` with GNU Arm Embedded tools
on PATH and Python Unicorn 2.1.4. This links the real sources against newlib-nano
and runs `main` on an emulated ARM926 with zeroed BSS and test-only syscall
traps, not a bootable image. Each capacity runs 20,000 queue turns against a
linear FIFO plus tag filtering, 511-byte messages, overflow and wrap checks.

With Arm GNU 15.2.1 `-Os`, the 2 KiB CMake Release ring object used 444 bytes
text and 2068 bytes BSS, no undefined references. The optional formatter and
port objects added 3819 bytes text and 241 bytes BSS before libc, alignment
or link-time garbage collection. The **formatter test executable** (including
test arrays and libc) measured text/data/BSS 13276/92/1620 bytes at 256 and
13300/92/5204 at 2048. Per-instruction SP sampling from entry through return
observed 568 bytes peak in each formatter test, including its caller and sink.
This is neither a worst-case bound nor a measurement of interrupt stack use.

Only the ring is libc- and heap-independent. The formatter requires libc
(including `vsnprintf` and string operations); nano still links allocation
routines. The exercised integer/string paths did not hit monitored allocator
entries or `_sbrk`. This does not certify all formats, floating-point support,
or other libc builds. Provide a bounded heap/syscalls or a deliberate no-heap
failure policy and remeasure the final image. Do not use the simulation traps
or an unbounded `_sbrk` in firmware. No physical timing or power was measured.
## services/debug/health
在本目录运行主机验证：

```sh
cmake -S . -B build-host -DBUILD_TESTING=ON
cmake --build build-host --config Release
ctest --test-dir build-host -C Release --output-on-failure
```

GNU Arm 15.2.1、ARM926EJ-S、Release `-Os`：对象 text 300 B，data/bss 0，单上下文 56 B，无未解析符号，无堆分配。采样 O(1)，栈检查最坏 O(bytes)，安排在非实时阶段。未上板测量延迟和功耗。
## services/debug
本目录可独立用 CMake + CTest 运行主机测试。GNU Arm 15.2.1、ARM926EJ-S、Release `-Os` 下库对象 text 493 B、data/bss 0，每个上下文 48 B，另计调用点及名称字符串。无堆分配、无忙等、无未解析符号；未实测功耗和硬件时序。
## services/crash
ARM GCC 15.2.1 `-Os -mcpu=arm926ej-s -marm -ffreestanding` 实测记录器对象
text 400 B，data/bss 0 B，无外部依赖。调用方记录槽 80 B、身份 36 B、输入帧 28 B。
无常驻任务、无堆，CRC 固定 576 次位迭代；板上时延、功耗及真实向量入口尚未测量。

```powershell
# 在 SDK 根目录：ARM GNU 工具在 PATH，Python 环境安装 Unicorn 2
python services/crash/tests/check_arm.py
# 或使用宿主 C11 工具链
cmake -S services/crash -B out/crash -DBUILD_TESTING=ON
cmake --build out/crash --config Debug
ctest --test-dir out/crash -C Debug --output-on-failure
# 在 YILink 根目录：使用项目虚拟环境；ARM GNU 工具缺席时 DWARF 集成测试跳过
$env:PYTHONPATH='src'
.venv/Scripts/python -m unittest discover -s tests -p test_crash.py -v
```
## services/trace

从 SDK 根目录使用独立 C11 主机工具链运行：

```sh
cmake -S services/trace -B out/trace -G Ninja -DBUILD_TESTING=ON
cmake --build out/trace
ctest --test-dir out/trace --output-on-failure
```
