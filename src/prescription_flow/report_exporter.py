"""
报告导出器：支持多格式（JSON/CSV/Markdown/HTML）导出异常分析报告
"""

import csv
import json
from datetime import datetime
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, asdict

from .anomaly_detector import AnomalyResult


@dataclass
class ReportMetadata:
    """报告元数据"""
    generated_at: str
    data_source: str
    total_prescriptions: int
    total_anomalies: int
    anomaly_rate: float
    analysis_version: str = "1.0.0"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class AnomalyDetailSection:
    """异常详情节"""
    prescription_id: str
    anomaly_type: str
    severity: float
    description: str
    dept: Optional[str]
    hop_index: Optional[int]
    details: Dict

    def to_dict(self) -> dict:
        return asdict(self)


class ReportExporter:
    """报告导出器"""

    def __init__(self):
        self.analysis_version = "1.0.0"

    def generate_metadata(
        self,
        data_source: str,
        total_prescriptions: int,
        total_anomalies: int,
    ) -> ReportMetadata:
        """生成报告元数据"""
        anomaly_rate = total_anomalies / max(1, total_prescriptions)
        return ReportMetadata(
            generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            data_source=data_source,
            total_prescriptions=total_prescriptions,
            total_anomalies=total_anomalies,
            anomaly_rate=anomaly_rate,
            analysis_version=self.analysis_version,
        )

    def generate_summary_section(
        self,
        anomalies: List[AnomalyResult],
        global_stats: Dict[str, Any],
    ) -> Dict[str, Any]:
        """生成汇总统计节"""
        if not anomalies:
            return {
                "total_anomalies": 0,
                "anomaly_types_breakdown": {},
                "dept_breakdown": {},
                "severity_stats": {
                    "avg": 0.0,
                    "max": 0.0,
                    "min": 0.0,
                },
            }

        # 按类型统计
        type_counts: Dict[str, int] = {}
        dept_counts: Dict[str, int] = {}
        severity_sum = 0.0
        severity_max = 0.0
        severity_min = 1.0

        for anomaly in anomalies:
            # 类型统计
            atype = anomaly.anomaly_type
            type_counts[atype] = type_counts.get(atype, 0) + 1

            # 科室统计
            if anomaly.dept:
                dept_counts[anomaly.dept] = dept_counts.get(anomaly.dept, 0) + 1

            # 严重程度统计
            severity_sum += anomaly.severity
            severity_max = max(severity_max, anomaly.severity)
            severity_min = min(severity_min, anomaly.severity)

        count = len(anomalies)
        return {
            "total_anomalies": count,
            "anomaly_types_breakdown": type_counts,
            "dept_breakdown": dept_counts,
            "severity_stats": {
                "avg": severity_sum / count if count > 0 else 0.0,
                "max": severity_max,
                "min": severity_min,
            },
            "top_depts_by_anomaly": sorted(
                dept_counts.items(),
                key=lambda x: x[1],
                reverse=True,
            )[:5],
            "top_anomaly_types": sorted(
                type_counts.items(),
                key=lambda x: x[1],
                reverse=True,
            ),
        }

    def generate_anomaly_detail_section(
        self,
        anomaly: AnomalyResult,
    ) -> AnomalyDetailSection:
        """生成单条异常详情节"""
        return AnomalyDetailSection(
            prescription_id=anomaly.prescription_id,
            anomaly_type=anomaly.anomaly_type,
            severity=anomaly.severity,
            description=anomaly.description,
            dept=anomaly.dept,
            hop_index=anomaly.hop_index,
            details=anomaly.details,
        )

    def export_to_json(
        self,
        anomalies: List[AnomalyResult],
        output_path: str,
        metadata: Optional[ReportMetadata] = None,
        summary: Optional[Dict[str, Any]] = None,
    ) -> None:
        """导出 JSON 格式报告"""
        export_data: Dict[str, Any] = {
            "report_type": "prescription_flow_anomaly_report",
        }

        if metadata:
            export_data["metadata"] = metadata.to_dict()

        if summary:
            export_data["summary"] = summary

        # 导出异常详情
        anomaly_details = []
        for anomaly in anomalies:
            detail = self.generate_anomaly_detail_section(anomaly)
            anomaly_details.append(detail.to_dict())

        export_data["anomalies"] = anomaly_details
        export_data["total_anomalies"] = len(anomalies)

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)

    def export_to_csv(
        self,
        anomalies: List[AnomalyResult],
        output_path: str,
    ) -> None:
        """导出 CSV 格式报告"""
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            # 表头
            writer.writerow([
                "prescription_id",
                "anomaly_type",
                "severity",
                "description",
                "dept",
                "hop_index",
                "details",
            ])

            # 数据行
            for anomaly in anomalies:
                writer.writerow([
                    anomaly.prescription_id,
                    anomaly.anomaly_type,
                    f"{anomaly.severity:.4f}",
                    anomaly.description,
                    anomaly.dept or "",
                    anomaly.hop_index if anomaly.hop_index is not None else "",
                    json.dumps(anomaly.details, ensure_ascii=False),
                ])

    def export_to_markdown(
        self,
        anomalies: List[AnomalyResult],
        summary: Dict[str, Any],
        output_path: str,
        metadata: Optional[ReportMetadata] = None,
    ) -> None:
        """导出 Markdown 格式报告"""
        lines = []

        # 标题
        lines.append("# 门诊处方流转异常分析报告\n")

        # 元数据
        if metadata:
            lines.append("## 报告信息\n")
            lines.append(f"- **生成时间**: {metadata.generated_at}")
            lines.append(f"- **数据来源**: {metadata.data_source}")
            lines.append(f"- **分析版本**: {metadata.analysis_version}")
            lines.append(f"- **总处方数**: {metadata.total_prescriptions}")
            lines.append(f"- **总异常数**: {metadata.total_anomalies}")
            lines.append(f"- **异常率**: {metadata.anomaly_rate:.2%}")
            lines.append("")

        # 汇总统计
        lines.append("## 异常汇总\n")
        lines.append(f"- **异常总数**: {summary.get('total_anomalies', 0)}")

        # 异常类型分布
        lines.append("\n### 异常类型分布\n")
        lines.append("| 类型 | 数量 |")
        lines.append("|------|------|")
        for atype, count in summary.get("top_anomaly_types", []):
            lines.append(f"| {atype} | {count} |")

        # 科室分布
        if summary.get("dept_breakdown"):
            lines.append("\n### 科室异常分布\n")
            lines.append("| 科室 | 异常数 |")
            lines.append("|------|--------|")
            for dept, count in summary.get("top_depts_by_anomaly", []):
                lines.append(f"| {dept} | {count} |")

        # 严重程度统计
        severity_stats = summary.get("severity_stats", {})
        lines.append("\n### 严重程度统计\n")
        lines.append(f"- **平均**: {severity_stats.get('avg', 0):.4f}")
        lines.append(f"- **最大**: {severity_stats.get('max', 0):.4f}")
        lines.append(f"- **最小**: {severity_stats.get('min', 0):.4f}")

        # 异常详情
        lines.append("\n## 异常详情\n")
        if anomalies:
            lines.append("| 处方ID | 类型 | 严重程度 | 科室 | 描述 |")
            lines.append("|--------|------|----------|------|------|")
            for anomaly in anomalies[:50]:  # 限制显示前50条
                desc_short = anomaly.description[:50] + "..." if len(anomaly.description) > 50 else anomaly.description
                lines.append(f"| {anomaly.prescription_id} | {anomaly.anomaly_type} | {anomaly.severity:.2f} | {anomaly.dept or 'N/A'} | {desc_short} |")
        else:
            lines.append("未检测到异常。")

        # 导出到文件
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    def export_to_html(
        self,
        anomalies: List[AnomalyResult],
        summary: Dict[str, Any],
        output_path: str,
        metadata: Optional[ReportMetadata] = None,
    ) -> None:
        """导出 HTML 格式报告（可选）"""
        html_lines = []

        # HTML 头部
        html_lines.append("""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>门诊处方流转异常分析报告</title>
    <style>
        body { font-family: "Microsoft YaHei", Arial, sans-serif; margin: 40px; background: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        h1 { color: #333; border-bottom: 3px solid #4CAF50; padding-bottom: 10px; }
        h2 { color: #555; margin-top: 30px; }
        .metadata { background: #f9f9f9; padding: 15px; border-radius: 5px; margin: 20px 0; }
        .metadata p { margin: 8px 0; }
        .stat-box { display: flex; gap: 20px; margin: 20px 0; }
        .stat { flex: 1; background: #4CAF50; color: white; padding: 20px; border-radius: 5px; text-align: center; }
        .stat h3 { margin: 0 0 10px 0; font-size: 14px; }
        .stat p { margin: 0; font-size: 24px; font-weight: bold; }
        table { width: 100%; border-collapse: collapse; margin: 20px 0; }
        th { background: #4CAF50; color: white; padding: 12px; text-align: left; }
        td { padding: 10px; border-bottom: 1px solid #ddd; }
        tr:hover { background: #f5f5f5; }
        .severity-high { color: #d32f2f; font-weight: bold; }
        .severity-medium { color: #f57c00; }
        .severity-low { color: #388e3c; }
        .type-skip { color: #d32f2f; }
        .type-backflow { color: #7b1fa2; }
        .type-timeout { color: #f57c00; }
        .type-statistical { color: #1976d2; }
    </style>
</head>
<body>
    <div class="container">
        <h1>门诊处方流转异常分析报告</h1>
""")

        # 报告信息
        if metadata:
            html_lines.append('        <div class="metadata">')
            html_lines.append(f'            <p><strong>生成时间:</strong> {metadata.generated_at}</p>')
            html_lines.append(f'            <p><strong>数据来源:</strong> {metadata.data_source}</p>')
            html_lines.append(f'            <p><strong>总处方数:</strong> {metadata.total_prescriptions}</p>')
            html_lines.append(f'            <p><strong>总异常数:</strong> {metadata.total_anomalies}</p>')
            html_lines.append(f'            <p><strong>异常率:</strong> {metadata.anomaly_rate:.2%}</p>')
            html_lines.append('        </div>')

        # 统计数字
        html_lines.append('        <div class="stat-box">')
        html_lines.append(f'            <div class="stat"><h3>异常总数</h3><p>{summary.get("total_anomalies", 0)}</p></div>')
        severity_stats = summary.get("severity_stats", {})
        avg_sev = severity_stats.get("avg", 0)
        html_lines.append(f'            <div class="stat"><h3>平均严重程度</h3><p>{avg_sev:.2f}</p></div>')
        html_lines.append(f'            <div class="stat"><h3>最高严重程度</h3><p>{severity_stats.get("max", 0):.2f}</p></div>')
        html_lines.append('        </div>')

        # 异常类型分布表格
        html_lines.append('        <h2>异常类型分布</h2>')
        html_lines.append('        <table>')
        html_lines.append('            <tr><th>异常类型</th><th>数量</th></tr>')
        for atype, count in summary.get("top_anomaly_types", []):
            html_lines.append(f'            <tr><td class="type-{atype.lower()}">{atype}</td><td>{count}</td></tr>')
        html_lines.append('        </table>')

        # 科室分布表格
        if summary.get("dept_breakdown"):
            html_lines.append('        <h2>科室异常分布</h2>')
            html_lines.append('        <table>')
            html_lines.append('            <tr><th>科室</th><th>异常数</th></tr>')
            for dept, count in summary.get("top_depts_by_anomaly", []):
                html_lines.append(f'            <tr><td>{dept}</td><td>{count}</td></tr>')
            html_lines.append('        </table>')

        # 异常详情表格
        html_lines.append('        <h2>异常详情</h2>')
        html_lines.append('        <table>')
        html_lines.append('            <tr><th>处方ID</th><th>类型</th><th>严重程度</th><th>科室</th><th>描述</th></tr>')
        for anomaly in anomalies[:100]:  # 限制显示前100条
            severity_class = "severity-high" if anomaly.severity > 0.7 else "severity-medium" if anomaly.severity > 0.4 else "severity-low"
            desc_short = anomaly.description[:60] + "..." if len(anomaly.description) > 60 else anomaly.description
            html_lines.append(f'            <tr>')
            html_lines.append(f'                <td>{anomaly.prescription_id}</td>')
            html_lines.append(f'                <td class="type-{anomaly.anomaly_type.lower()}">{anomaly.anomaly_type}</td>')
            html_lines.append(f'                <td class="{severity_class}">{anomaly.severity:.2f}</td>')
            html_lines.append(f'                <td>{anomaly.dept or "N/A"}</td>')
            html_lines.append(f'                <td>{desc_short}</td>')
            html_lines.append(f'            </tr>')
        html_lines.append('        </table>')

        # HTML 尾部
        html_lines.append("""    </div>
</body>
</html>""")

        # 导出到文件
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(html_lines))