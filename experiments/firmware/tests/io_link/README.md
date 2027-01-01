# ARM926 离线 I/O 链接探针

在 Firmware 根目录执行（需要 Ninja、CMake 3.21+、Arm GNU Toolchain）：

```sh
cmake -S tests/io_link -B tests/io_link/out -G Ninja
cmake --build tests/io_link/out
```

默认使用同级 BetterM1-SDK 工作树，可在配置时指定 `-DSDK=/absolute/path/to/BetterM1-SDK`。不下载 SDK，不依赖固件主构建。选择 FOTG210 物理 CDC（含控制器绑定、物理 HAL、TinyUSB 和描述符），SD 只引用 `m1_sd_bind`、`sd_open_hc_discover`、`sd_read_sector`。探针只取函数地址；无启动代码，ELF 入口为零，VID/PID 均为零，仅用于分析，切勿部署。

首先用 `-nostdlib -r --gc-sections -u io_roots` 提取 SDK 静态依赖，输出 `.rel`、`.sdk.map` 和 `nm -u`；再显式加入 libc、libgcc，输出 `.elf` 和 `.map`。检查最终未解析符号、接口保留情况和 `sd_write_sector` 未链接。重复 build 会重新执行检查。

实测 SDK HEAD `03ce26574e1867f86abd6e9ac365692289c7e117`，GCC 15.2.1，`-Os -mcpu=arm926ej-s -marm -mfloat-abi=soft`，ELF 属性 v5TEJ。GNU size 字节数如下：

| 组 | SDK 未解析 | 最终 text（含只读数据） | data | bss | 其中探针地址表（已计入 text） |
|---|---|---:|---:|---:|---:|
| usb | memcpy, memset | 22272 | 21 | 4524 | 52 |
| sd | 无 | 2664 | 0 | 0 | 12 |
| both | memcpy, memset | 24936 | 21 | 4524 | 64 |

USB 和组合的 map 仅从 libc 抽取 memcpy、memset，无 libgcc 对象；三组最终均无未解析符号，未链接原厂固件或原厂库。静态闭合不等于已脱离原厂启动环境：USB 所有权、连接检测、时钟和 DMA 前提，以及 SD 主机独占、总线预配置和映射仍需平台保证。未验证硬件状态。尺寸不含启动、栈、调用方缓冲区（如 SD 512 字节扇区）、平台回调或固件布局空洞。
