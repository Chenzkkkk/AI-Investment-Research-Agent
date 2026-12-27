# Kronos 日线模型接入

单股「技术与量价」和 A 股联合研究复用已有 OHLCV 快照，用 CPU 运行 [Kronos-mini](https://huggingface.co/NeoQuasar/Kronos-mini) 和 [Kronos-Tokenizer-2k](https://huggingface.co/NeoQuasar/Kronos-Tokenizer-2k)。[Kronos 源码及许可](https://github.com/shiyu-coder/Kronos/blob/67b630e67f6a18c9e9be918d9b4337c960db1e9a/LICENSE) 为 MIT，两个模型卡也标注 MIT。

## Windows 安装

在项目根目录使用应用原有的 Python 3.11 环境执行。推理依赖装在项目内的独立虚拟环境中。源代码与权重固定版本，运行时验证哈希，使用本地 safetensors 文件。

```powershell
git clone https://github.com/shiyu-coder/Kronos.git external/Kronos
git -C external/Kronos checkout --detach 67b630e67f6a18c9e9be918d9b4337c960db1e9a
python -m venv --system-site-packages data/kronos/runtime
& ./data/kronos/runtime/Scripts/python.exe -m pip install 'torch==2.15.0+cpu' --extra-index-url https://download.pytorch.org/whl/cpu 'einops==0.8.1' 'huggingface_hub==0.33.1' 'safetensors==0.6.2'
$revisions = @{
    'Kronos-mini' = 'f4e68697d9d5aed55cef5c96aabc3376bcad9f81'
    'Kronos-Tokenizer-2k' = '26966d0035065a0cae0ebad7af8ece35bc1fb51c'
}
foreach ($name in $revisions.Keys) {
    $dir = Join-Path 'data/kronos' $name
    New-Item -ItemType Directory -Force $dir | Out-Null
    foreach ($file in @('config.json', 'model.safetensors')) {
        Invoke-WebRequest "https://huggingface.co/NeoQuasar/$name/resolve/$($revisions[$name])/$file" -OutFile (Join-Path $dir $file)
    }
}
```

在本地 `.env` 中设 `ENABLE_KRONOS=true` 并重新发起研究。可问「用 Kronos 评估 601138 的未来五个交易日走势，并和持平基线比较」。

## 评估口径

- 用 64 根历史日线输入，检验最近八个互不重叠的五根日线目标区间。以第 5 根收盘价的平均绝对百分比误差对照持平基线。评估时只传入目标日期。
- 对照误差优于基线、最新日线覆盖截至当前的已完成交易日、且公开交易日历覆盖未来五个交易日时，报告可引用实验性收盘价情景。
- 记录来源、日期、复权口径、数据快照和模型版本。历史对照按观测日线，停牌、缺失日线及公司行动可能影响结果。八次单股对照只用于研究诊断，评级和候选排序沿用原有研究证据。
