# Outpatient Prescription Flow Topology Anomaly Detector

**Prescription Flow Topology Anomaly Detector**

Tracks the full lifecycle of outpatient prescriptions from prescribing in clinic → billing → pharmacy → dispensing, constructs flow topology graphs, detects anomalous flow paths (skipped steps, detours, prolonged stays), and generates explainable anomaly reports to help IT and pharmacy departments identify workflow anomalies and performance bottlenecks in HIS prescription channels.

## Project Overview

This tool addresses the multi-stage flow of outpatient prescriptions within HIS systems in hospital settings. Through topology analysis and anomaly detection algorithms, it automatically discovers the following anomaly patterns:

- **Skipped Step Anomaly**: Prescriptions bypass required stages (e.g., dispensing without billing)
- **Backflow Anomaly**: Timestamps violate normal flow sequence
- **Prolonged Stay Anomaly**: Unusually long duration at a specific stage
- **Excessive Path Length**: Number of flow stages exceeds reasonable range

## Tech Stack

- **Python**: Data processing, topology analysis (NetworkX), feature extraction, statistical anomaly detection (scikit-learn), LLM report generation
- **TypeScript/Node.js**: CLI interaction interface, output formatting

## Core Features

### Data Simulator

Generates outpatient prescription flow data conforming to real HIS formats, supports normal flows and various anomaly flow injection for testing and demonstration.

### Topology Builder

Constructs directed graphs of prescription flows based on NetworkX, extracts topology features (hop count, path length, department sequences, etc.).

### Anomaly Detection Engine

- **Rule-based Detection**: Domain rules (skipped steps, backflow, timeout)
- **Statistical Detection**: Isolation Forest + Z-score multi-dimensional anomaly detection

### Department Flow Fingerprint

Analyzes prescription flow characteristics of each department, builds department-level flow baselines, and detects characteristic drift.

### LLM Report Generation

Integrates OpenAI/Claude API to generate natural language anomaly analysis reports, supports Chinese descriptions and department-level summaries.

### Root Cause Analysis

Locates which hop the anomaly occurred at, identifies responsible departments, and generates actionable improvement suggestions.

## Quick Start

### Environment Requirements

- Python 3.10+
- Node.js 18+

### Installation

```bash
# Python dependencies
pip install -r requirements.txt

# Node.js dependencies
npm install

# Compile TypeScript
npx tsc
```

### Generate Simulated Data

```bash
python -m prescription_flow simulate --count 500 --output data/sample_flows.csv
```

### Analyze Prescription Flow

```bash
python -m prescription_flow analyze --input data/sample_flows.csv --output data/report.json
```

### Generate Report

```bash
python -m prescription_flow report --input data/report.json --format markdown --output data/report.md
```

## Project Structure

```
prescription-flow-topology-analyzer/
├── src/                      # Python source code
│   └── prescription_flow/
│       ├── __init__.py
│       ├── data_simulator.py    # Data simulator
│       ├── topology_builder.py  # Topology builder
│       ├── feature_extractor.py # Feature extractor
│       ├── anomaly_detector.py  # Anomaly detection engine
│       └── report_generator.py  # LLM report generator
├── src-ts/                   # TypeScript CLI source code
│   ├── index.ts              # Main entry
│   ├── commands/             # Subcommands
│   ├── formatters/           # Output formatting
│   └── utils/                # Utilities
├── data/                     # Data directory
├── tests/                    # Python unit tests
└── README.md
```

## Configuration

Configure API keys in `.env` file (optional, template reports are used when not configured):

```env
OPENAI_API_KEY=your_openai_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here
```

## Output Example

Anomaly detection result example:

```
Prescription ID  Department    Anomaly Type     Score  Description
--------------  -----------  ---------------  ------  -----------------------
RX-2024-001     Gynecology    Skipped Step      0.92   Bypassed billing stage
RX-2024-002     Chronic Dis.  Prolonged Stay   0.87   Pharmacy reception timeout
RX-2024-003     Emergency     Backflow         0.95   Timestamp sequence violated
```

## License

MIT

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
