# 门诊处方流转拓扑异常检测器

**Prescription Flow Topology Anomaly Detector**

追踪门诊处方从诊间开方 → 收费 → 药房 → 取药的全流程，构建流转拓扑图，检测异常流转路径（跳步、绕路、超时停留），生成可解释的异常报告，帮助信息科、药剂科发现HIS处方通道的流程异常与性能瓶颈。

## 项目简介

本工具针对医院门诊处方在 HIS 系统中的多环节流转场景，通过拓扑分析与异常检测算法，自动发现以下异常模式：

- **跳步异常**：处方跳过必经环节（如未收费直接发药）
- **逆流异常**：时间戳违反正常流转顺序
- **超时停留**：某环节耗时异常长
- **路径过长**：流转环节数超出合理范围

## 技术栈

- **Python**：数据处理、拓扑分析（NetworkX）、特征提取、统计异常检测（scikit-learn）、LLM 报告生成
- **TypeScript/Node.js**：CLI 交互界面、输出格式化

## 核心功能

### 数据模拟器

生成符合真实 HIS 格式的门诊处方流转数据，支持正常流与多种异常流注入，便于测试与演示。

### 拓扑构建器

基于 NetworkX 构建处方流转有向图，提取拓扑特征（hop count、path length、部门序列等）。

### 异常检测引擎

- **规则检测**：基于领域规则（跳步、逆流、超时）
- **统计检测**：Isolation Forest + Z-score 多维异常检测

### 科室流转指纹

分析各科室的处方流转特征，构建科室级流转基准，发现特征漂移。

### LLM 报告生成

集成 OpenAI/Claude API，生成自然语言异常分析报告，支持中文描述与科室级汇总。

### 根因分析

定位异常发生在哪一跳，识别责任科室，生成可操作的改进建议。

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+

### 安装

```bash
# Python 依赖
pip install -r requirements.txt

# Node.js 依赖
npm install

# 编译 TypeScript
npx tsc
```

### 生成模拟数据

```bash
python -m prescription_flow simulate --count 500 --output data/sample_flows.csv
```

### 分析处方流转

```bash
python -m prescription_flow analyze --input data/sample_flows.csv --output data/report.json
```

### 生成报告

```bash
python -m prescription_flow report --input data/report.json --format markdown --output data/report.md
```

## 项目结构

```
prescription-flow-topology-analyzer/
├── src/                      # Python 源代码
│   └── prescription_flow/
│       ├── __init__.py
│       ├── data_simulator.py    # 数据模拟器
│       ├── topology_builder.py  # 拓扑构建器
│       ├── feature_extractor.py # 特征提取器
│       ├── anomaly_detector.py  # 异常检测引擎
│       └── report_generator.py  # LLM 报告生成器
├── src-ts/                   # TypeScript CLI 源代码
│   ├── index.ts              # 主入口
│   ├── commands/             # 子命令
│   ├── formatters/           # 输出格式化
│   └── utils/                # 工具函数
├── data/                     # 数据目录
├── tests/                    # Python 单元测试
└── README.md
```

## 配置

在 `.env` 文件中配置 API key（可选，不配置时使用模板报告）：

```env
OPENAI_API_KEY=your_openai_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here
```

## 输出示例

异常检测结果示例：

```
处方ID        科室      异常类型       异常得分  描述
----------  --------  ------------  ---------  -----------------------
RX-2024-001  妇儿科    跳步异常         0.92     跳过收费环节
RX-2024-002  慢病科    超时停留         0.87     药房接收环节停留超时
RX-2024-003  急诊      逆流异常         0.95     时间戳顺序违反
```

## License

MIT

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
