#!/bin/bash
# e2e_test.sh - End-to-End Integration Test Script
# Tests the full pipeline: simulate -> analyze -> report

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

echo "========================================"
echo "Prescription Flow Analyzer - E2E Test"
echo "========================================"
echo ""

# Default values
COUNT=${COUNT:-100}
ANOMALY_RATE=${ANOMALY_RATE:-0.12}
PYTHON_CMD="python -m prescription_flow.__main__"

# Step 1: Generate simulated data
echo "[Step 1/5] Generating simulated data..."
TEST_DATA_FILE="data/e2e_test_flows.csv"

$PYTHON_CMD simulate --count $COUNT --anomaly-rate $ANOMALY_RATE --output $TEST_DATA_FILE

if [ ! -f "$TEST_DATA_FILE" ]; then
    echo "[FAILED] Simulated data file not created: $TEST_DATA_FILE"
    exit 1
fi
LINE_COUNT=$(wc -l < "$TEST_DATA_FILE")
echo "[OK] Generated $LINE_COUNT lines -> $TEST_DATA_FILE"

# Step 2: Analyze the data
echo ""
echo "[Step 2/5] Analyzing prescription flow data..."
REPORT_JSON_FILE="data/e2e_report.json"

$PYTHON_CMD analyze --input $TEST_DATA_FILE --output $REPORT_JSON_FILE

if [ ! -f "$REPORT_JSON_FILE" ]; then
    echo "[FAILED] Analysis report not created: $REPORT_JSON_FILE"
    exit 1
fi

# Parse and validate JSON report using Python with proper encoding
TOTAL_PRESCRIPTIONS=$(python -c "import json; print(json.load(open('$REPORT_JSON_FILE', encoding='utf-8'))['total_prescriptions'])")
TOTAL_ANOMALIES=$(python -c "import json; print(json.load(open('$REPORT_JSON_FILE', encoding='utf-8'))['total_anomalies'])")
ANOMALY_RATE=$(python -c "import json; print(json.load(open('$REPORT_JSON_FILE', encoding='utf-8'))['anomaly_rate'])")

if [ -z "$TOTAL_PRESCRIPTIONS" ]; then
    echo "[FAILED] Invalid report JSON - missing total_prescriptions"
    exit 1
fi
echo "[OK] Analysis complete - detected $TOTAL_ANOMALIES anomalies (rate: $ANOMALY_RATE)"

# Step 3: Generate Markdown report
echo ""
echo "[Step 3/5] Generating Markdown report..."
MARKDOWN_REPORT_FILE="data/e2e_report.md"

$PYTHON_CMD report --input $REPORT_JSON_FILE --format markdown --output $MARKDOWN_REPORT_FILE --no-llm

if [ ! -f "$MARKDOWN_REPORT_FILE" ]; then
    echo "[FAILED] Markdown report not created: $MARKDOWN_REPORT_FILE"
    exit 1
fi
echo "[OK] Markdown report generated -> $MARKDOWN_REPORT_FILE"

# Step 4: Generate CSV report
echo ""
echo "[Step 4/5] Generating CSV report..."
CSV_REPORT_FILE="data/e2e_report.csv"

$PYTHON_CMD report --input $REPORT_JSON_FILE --format csv --output $CSV_REPORT_FILE

if [ ! -f "$CSV_REPORT_FILE" ]; then
    echo "[FAILED] CSV report not created: $CSV_REPORT_FILE"
    exit 1
fi
CSV_LINE_COUNT=$(wc -l < "$CSV_REPORT_FILE")
echo "[OK] CSV report generated ($CSV_LINE_COUNT lines) -> $CSV_REPORT_FILE"

# Step 5: Test fallback report generation (without LLM)
echo ""
echo "[Step 5/5] Testing fallback report generation (no LLM)..."
$PYTHON_CMD report --input $REPORT_JSON_FILE --format json --no-llm --output /dev/null > /dev/null 2>&1
echo "[OK] Fallback report generation works"

# Validate output content
echo ""
echo "========================================"
echo "Validating output content..."
echo "========================================"

# Check Markdown report content
MARKDOWN_CONTENT=$(cat "$MARKDOWN_REPORT_FILE")
if ! echo "$MARKDOWN_CONTENT" | grep -q "异常汇总报告"; then
    echo "[FAILED] Markdown report missing expected header"
    exit 1
fi
echo "[OK] Markdown report content is correct"

# Check CSV report content
CSV_FIRST_LINE=$(head -1 "$CSV_REPORT_FILE")
if ! echo "$CSV_FIRST_LINE" | grep -q "prescription_id"; then
    echo "[FAILED] CSV report missing expected header"
    exit 1
fi
echo "[OK] CSV report content is correct"

# Check JSON report content
ANOMALIES_COUNT=$(python -c "import json; print(len(json.load(open('$REPORT_JSON_FILE', encoding='utf-8'))['anomalies']))")
if [ "$ANOMALIES_COUNT" -eq 0 ]; then
    echo "[FAILED] JSON report missing anomalies array"
    exit 1
fi
echo "[OK] JSON report content is correct"

echo ""
echo "========================================"
echo "ALL TESTS PASSED!"
echo "========================================"
echo ""
echo "Generated files:"
echo "  - $TEST_DATA_FILE"
echo "  - $REPORT_JSON_FILE"
echo "  - $MARKDOWN_REPORT_FILE"
echo "  - $CSV_REPORT_FILE"
echo ""
echo "To clean up test files, run:"
echo "  rm -f data/e2e_*"

exit 0