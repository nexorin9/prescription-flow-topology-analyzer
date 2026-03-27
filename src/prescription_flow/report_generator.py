"""
LLM 报告生成器：生成自然语言异常分析报告
"""

import os
import json
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, asdict

from .data_simulator import PrescriptionFlowEvent
from .anomaly_detector import AnomalyResult


@dataclass
class ReportSummary:
    """报告摘要"""
    total_prescriptions: int
    total_anomalies: int
    anomaly_rate: float
    anomaly_types_breakdown: Dict[str, int]
    dept_breakdown: Dict[str, int]
    top_depts_by_anomaly: List[Tuple[str, float]]


class LLMReportGenerator:
    """LLM 报告生成器"""

    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4o-mini"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        self.use_llm = bool(self.api_key)

    def build_prompt(
        self,
        anomaly: AnomalyResult,
        context_stats: Dict,
    ) -> str:
        """构建 LLM prompt"""
        prompt = f"""你是一名医院信息科数据分析专家。请分析以下处方流转异常：

## 异常信息
- 处方ID: {anomaly.prescription_id}
- 异常类型: {anomaly.anomaly_type}
- 严重程度: {anomaly.severity:.2f}
- 描述: {anomaly.description}
- 科室: {anomaly.dept}

## 异常详情
{json.dumps(anomaly.details, ensure_ascii=False, indent=2)}

## 全局统计
- 总处方数: {context_stats.get('total_prescriptions', 0)}
- 总异常数: {context_stats.get('total_anomalies', 0)}
- 异常率: {context_stats.get('anomaly_rate', 0):.2%}
- 各环节平均耗时: {json.dumps(context_stats.get('action_avgs', {}), ensure_ascii=False, indent=2)}

请用专业但易懂的语言，解释这个异常的可能的产生原因、对业务的影响，并给出改进建议。

请用中文回答，格式如下：
### 异常分析
[你的分析]

### 可能原因
[列出2-3个可能的原因]

### 业务影响
[分析对医院运营的影响]

### 改进建议
[给出1-2个可操作的建议]
"""
        return prompt

    def generate_narrative(
        self,
        anomaly: AnomalyResult,
        features: Optional[Dict] = None,
        dept_context: Optional[Dict] = None,
    ) -> str:
        """生成自然语言异常描述"""
        if self.use_llm:
            return self._generate_with_llm(anomaly, features, dept_context)
        else:
            return self._fallback_generate(anomaly, features, dept_context)

    def _generate_with_llm(
        self,
        anomaly: AnomalyResult,
        features: Optional[Dict],
        dept_context: Optional[Dict],
    ) -> str:
        """使用 LLM 生成报告"""
        try:
            import openai
        except ImportError:
            return self._fallback_generate(anomaly, features, dept_context)

        context_stats = dept_context or {}
        prompt = self.build_prompt(anomaly, context_stats)

        try:
            client = openai.OpenAI(api_key=self.api_key)
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一名专业的医院信息科数据分析专家。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=500,
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"LLM 调用失败: {str(e)}\n\n{self._fallback_generate(anomaly, features, dept_context)}"

    def _fallback_generate(
        self,
        anomaly: AnomalyResult,
        features: Optional[Dict],
        dept_context: Optional[Dict],
    ) -> str:
        """无 LLM 时的模板生成"""
        type_descriptions = {
            "SKIP": "跳步异常",
            "BACKFLOW": "逆流异常",
            "TIMEOUT": "单环节超时",
            "TOTAL_TIMEOUT": "总流转超时",
            "ORPHAN": "孤立事件",
            "STATISTICAL": "统计异常",
        }

        type_analysis = {
            "SKIP": """### 异常分析
该处方在流转过程中跳过了某些必需环节。

### 可能原因
1. HIS系统接口调用失败，导致环节记录丢失
2. 药房接收环节未触发计费确认
3. 紧急情况下的手工绕过流程

### 业务影响
可能导致药品发放与处方记录不一致，影响药房盘点和医保对账。

### 改进建议
1. 检查HIS接口日志，确认环节记录是否正常上传
2. 排查药房接收窗口的硬件设备故障""",

            "BACKFLOW": """### 异常分析
该处方的时间戳顺序违反正常流转规律，后续环节的时间早于前面的环节。

### 可能原因
1. 服务器时间同步问题导致时间戳记录错误
2. 数据采集延迟导致实际顺序与记录顺序不符
3. 并发操作导致的时间戳冲突

### 业务影响
严重影响处方流转追踪的准确性，可能导致医疗安全问题。

### 改进建议
1. 检查各环节服务器的时间同步（NTP）配置
2. 审查数据采集程序的并发处理逻辑""",

            "TIMEOUT": """### 异常分析
该处方在某个环节停留时间异常长。

### 可能原因
1. 药房高峰期排队等待
2. 药品备货困难或库存不足
3. 系统响应缓慢或网络延迟

### 业务影响
延长患者等待时间，影响就医体验和满意度。

### 改进建议
1. 分析高峰期流量，优化药房人员排班
2. 检查系统性能，排查网络或数据库瓶颈""",

            "TOTAL_TIMEOUT": """### 异常分析
该处方的完整流转时间超过正常范围。

### 可能原因
1. 多个环节累积延迟
2. 患者未及时取药导致流程中断后恢复
3. 系统故障导致流程暂停

### 业务影响
影响科室绩效考核和患者满意度。

### 改进建议
1. 追踪各环节耗时分布，定位瓶颈环节
2. 建立超时预警机制，提前介入处理""",

            "STATISTICAL": """### 异常分析
该处方在多维特征空间中存在明显偏离。

### 可能原因
1. 罕见科室或特殊处方类型
2. 业务流程异常但未被规则捕获
3. 数据采集或处理错误

### 业务影响
需要人工复核确认是否存在问题。

### 改进建议
1. 关联分析同类型处方的流转模式
2. 检查数据完整性""",
        }

        return type_analysis.get(
            anomaly.anomaly_type,
            f"""### 异常分析
检测到{type_descriptions.get(anomaly.anomaly_type, '未知')}。

### 可能原因
需进一步调查具体原因。

### 业务影响
待评估。

### 改进建议
建议检查相关系统日志。
"""
        )

    def generate_summary_report(
        self,
        all_anomalies: List[AnomalyResult],
        global_stats: Dict,
    ) -> str:
        """生成汇总报告"""
        if not all_anomalies:
            return "本周期未检测到异常处方流转。"

        # 统计各类异常数量
        type_counts = {}
        dept_counts = {}
        total_severity = 0.0

        for anomaly in all_anomalies:
            type_counts[anomaly.anomaly_type] = type_counts.get(anomaly.anomaly_type, 0) + 1
            if anomaly.dept:
                dept_counts[anomaly.dept] = dept_counts.get(anomaly.dept, 0) + 1
            total_severity += anomaly.severity

        # 按科室异常率排序
        total_per_dept = global_stats.get("dept_totals", {})
        dept_anomaly_rates = []
        for dept, count in dept_counts.items():
            total = total_per_dept.get(dept, 1)
            rate = count / total if total > 0 else 0
            dept_anomaly_rates.append((dept, rate))

        dept_anomaly_rates.sort(key=lambda x: x[1], reverse=True)

        avg_severity = total_severity / len(all_anomalies)

        report = f"""## 门诊处方流转异常汇总报告

### 总体统计
- 分析处方总数: {global_stats.get('total_prescriptions', 'N/A')}
- 检测到异常数: {len(all_anomalies)}
- 平均严重程度: {avg_severity:.2f}
- 异常率: {len(all_anomalies) / max(1, global_stats.get('total_prescriptions', 1)):.2%}

### 异常类型分布
"""
        for atype, count in sorted(type_counts.items(), key=lambda x: x[1], reverse=True):
            report += f"- {atype}: {count} 例\n"

        report += """
### 科室异常率排行
"""
        for dept, rate in dept_anomaly_rates[:5]:
            report += f"- {dept}: {rate:.2%}\n"

        report += """
### 建议措施
1. 优先处理高严重程度的异常处方
2. 关注高异常率科室的业务流程
3. 建立长效监控机制
"""

        return report

    def explain_anomaly_type(
        self,
        anomaly_type: str,
        examples: List[AnomalyResult],
    ) -> str:
        """解释异常类型及典型案例"""
        explanations = {
            "SKIP": """## 跳步异常 (SKIP)

### 定义
处方流转过程中跳过了必需的环节，如未经过收费直接到药房，或未经过药房接收直接发药。

### 典型案例
""",
            "BACKFLOW": """## 逆流异常 (BACKFLOW)

### 定义
处方事件的时间戳顺序违反正常流转顺序，后续环节的时间早于前面环节。

### 典型案例
""",
            "TIMEOUT": """## 单环节超时 (TIMEOUT)

### 定义
处方在某个特定环节的停留时间超过正常范围。

### 典型案例
""",
            "TOTAL_TIMEOUT": """## 总流转超时 (TOTAL_TIMEOUT)

### 定义
处方从开方到签收的总流转时间超过正常范围。

### 典型案例
""",
            "ORPHAN": """## 孤立事件 (ORPHAN)

### 定义
处方仅有少量事件记录，流转路径不完整。

### 典型案例
""",
            "STATISTICAL": """## 统计异常 (STATISTICAL)

### 定义
通过多维统计方法检测到的异常，多个特征同时偏离正常范围。

### 典型案例
""",
        }

        explanation = explanations.get(anomaly_type, "未知异常类型")
        explanation += f"检测到 {len(examples)} 例\n\n"

        for i, ex in enumerate(examples[:3], 1):
            explanation += f"{i}. 处方ID: {ex.prescription_id}, 科室: {ex.dept}, 严重程度: {ex.severity:.2f}\n"

        return explanation

    def generate_dept_analysis(self, dept_anomalies: Dict[str, List[AnomalyResult]]) -> str:
        """生成科室级分析"""
        if not dept_anomalies:
            return "暂无科室级异常数据。"

        report = "## 各科室异常分析\n\n"

        for dept, anomalies in sorted(dept_anomalies.items(), key=lambda x: len(x[1]), reverse=True):
            if not anomalies:
                continue

            avg_severity = sum(a.severity for a in anomalies) / len(anomalies)
            type_dist = {}
            for a in anomalies:
                type_dist[a.anomaly_type] = type_dist.get(a.anomaly_type, 0) + 1

            report += f"""### {dept}
- 异常数量: {len(anomalies)}
- 平均严重程度: {avg_severity:.2f}
- 异常类型分布: {', '.join(f'{k}:{v}' for k, v in sorted(type_dist.items(), key=lambda x: x[1], reverse=True))}

"""

        return report
