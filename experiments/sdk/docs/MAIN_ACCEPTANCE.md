# CHAIN-01B · MAIN 装载验收

## 适用条件

仅主机模型。依赖本地同级 YILoader、BetterM1-SDK、BetterM1-Firmware、CMake 3.21+、Ninja、主机 C 编译器、GNU Arm Embedded、Python 与 Unicorn 2.1.4。禁用 FetchContent 网络下载。测试不打开物理设备，不生成机身启动包。

## 复现（Windows，工作区根目录）

```powershell
cmake -S YILoader -B YILoader/out/chain01b -G 'Visual Studio 17 2022' -A x64 -DYILOADER_MONITOR=ON -DFETCHCONTENT_FULLY_DISCONNECTED=ON "-DFETCHCONTENT_SOURCE_DIR_BETTERM1_SDK=$pwd/BetterM1-SDK"
cmake --build YILoader/out/chain01b --config Release --target chain_model
$elf='BetterM1-Firmware/build/arm-local/MAIN.ELF'
python -B BetterM1-Firmware/tests/run_main.py $elf YILoader/out/chain01b/Release/chain_model.exe
python -B BetterM1-Firmware/tests/test_layout.py $elf
python -B BetterM1-Firmware/tests/check_vectors.py $elf
```

## 判据

1. 装载：输入只读。错误 CRC 必须退出 5 且无镜像输出。正确输入由 `yl_stage` 装入 20480 B 隔离槽；逐段比较文件字节与零尾。CRC 来自当前文件，只作检错，不证明可信身份。
2. 执行：模拟器接收完整隔离槽。阶段 2、marker=1、错误位 0；心跳递增，偶数序号前后一致，摘要复算一致；栈底保护完整，异常记录为空。
3. 失败：自检阶段 3，DATA 错误 1、常量错误 4、两者错误 5；均预期心跳 0。异常入口单独注入，记录向量号、LR、SPSR 后停止。其他停滞或观察丢失判 INCONCLUSIVE，不推定 WDT。

## 机身准入：BLOCKED

机主确认已备份、物理可控。未核实独立恢复入口及只读介质约束、镜像身份、存活区与页表互斥、缓存及向量有效性、外设/IRQ/DMA 隔离、WDT 监督方与时限、断电恢复验证。每项未知均不放行。模型不具有硬件移交分支，本文不是板级操作步骤。
