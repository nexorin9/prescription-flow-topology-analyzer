"""
异常根因分析模块：对检测到的异常进行根因分析，归因到具体环节和科室
"""

import numpy as np
from typing import List, Dict, Tuple, Optional, Any
from collections import defaultdict
from dataclasses import dataclass, field

from .data_simulator import PrescriptionFlowEvent, ActionType
from .models import AnomalyResult
from .topology_builder import PrescriptionTopologyBuilder
from .dept_fingerprint_analyzer import DeptFingerprintAnalyzer


@dataclass
class AnomalyAttribution:
    """异常归属分析结果"""
    prescription_id: str
    anomaly_type: str
    culprit_hop_index: Optional[int]
    culprit_action: Optional[str]
    culprit_dept: Optional[str]
    confidence: float  # 0.0 - 1.0
    reasoning: str
    affected_nodes: List[int] = field(default_factory=list)


@dataclass
class AnomalyContribution:
    """异常贡献度分析"""
    prescription_id: str
    anomaly_type: str
    contribution_score: float  # 0.0 - 1.0
    compared_to_global_avg: float
    dept_percentile: float  # 该科室在该异常类型上的百分位排名


@dataclass
class ActionableInsight:
    """可操作的改进建议"""
    insight_type: str  # PROCESS_OPTIMIZATION, SYSTEM_CONFIG, TRAINING, MONITORING
    target_dept: Optional[str]
    target_hop: Optional[str]
    priority: int  # 1-5, 1 is highest
    severity_impact: float  # 0.0 - 1.0
    affected_prescriptions: int
    description: str
    recommended_action: str
    expected_improvement: str


class RootCauseAnalyzer:
    """异常根因分析器"""

    # 标准流转环节序列
    STANDARD_ACTIONS = [
        ActionType.PRESCRIBED.value,
        ActionType.CHARGED.value,
        ActionType.PHARMACY_RECEIVED.value,
        ActionType.DISPENSED.value,
        ActionType.SIGNED.value,
    ]

    # 环节中文字典
    ACTION_NAMES = {
        ActionType.PRESCRIBED.value: "诊间开方",
        ActionType.CHARGED.value: "收费",
        ActionType.PHARMACY_RECEIVED.value: "药房接收",
        ActionType.DISPENSED.value: "发药",
        ActionType.SIGNED.value: "签收",
    }

    def __init__(self):
        self.topology_builder = PrescriptionTopologyBuilder()
        self.dept_analyzer = DeptFingerprintAnalyzer()
        self._global_stats: Dict[str, Any] = {}
        self._dept_stats: Dict[str, Dict] = {}

    def _parse_timestamp(self, ts: str):
        """解析时间戳"""
        from datetime import datetime
        try:
            return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S.%f")
        except ValueError:
            try:
                return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                return datetime.now()

    def set_global_stats(self, global_stats: Dict[str, Any]):
        """设置全局统计数据"""
        self._global_stats = global_stats

    def set_dept_stats(self, dept_stats: Dict[str, Dict]):
        """设置科室统计数据"""
        self._dept_stats = dept_stats

    def attribute_anomaly(
        self,
        anomaly: AnomalyResult,
        events: List[PrescriptionFlowEvent],
    ) -> AnomalyAttribution:
        """
        定位异常发生在哪一跳

        Args:
            anomaly: 异常检测结果
            events: 处方流转事件列表

        Returns:
            AnomalyAttribution: 异常归属分析结果
        """
        sorted_events = sorted(events, key=lambda e: e.timestamp)

        if not sorted_events:
            return AnomalyAttribution(
                prescription_id=anomaly.prescription_id,
                anomaly_type=anomaly.anomaly_type,
                culprit_hop_index=None,
                culprit_action=None,
                culprit_dept=None,
                confidence=0.0,
                reasoning="无事件数据",
            )

        # 根据异常类型进行归属分析
        if anomaly.anomaly_type == "SKIP":
            return self._attribute_skip_anomaly(anomaly, sorted_events)
        elif anomaly.anomaly_type == "BACKFLOW":
            return self._attribute_backflow_anomaly(anomaly, sorted_events)
        elif anomaly.anomaly_type in ("TIMEOUT", "TOTAL_TIMEOUT"):
            return self._attribute_timeout_anomaly(anomaly, sorted_events)
        elif anomaly.anomaly_type == "ORPHAN":
            return self._attribute_orphan_anomaly(anomaly, sorted_events)
        elif anomaly.anomaly_type == "STATISTICAL":
            return self._attribute_statistical_anomaly(anomaly, sorted_events)
        else:
            return AnomalyAttribution(
                prescription_id=anomaly.prescription_id,
                anomaly_type=anomaly.anomaly_type,
                culprit_hop_index=anomaly.hop_index,
                culprit_action=None,
                culprit_dept=anomaly.dept,
                confidence=0.5,
                reasoning=f"未知异常类型: {anomaly.anomaly_type}",
            )

    def _attribute_skip_anomaly(
        self,
        anomaly: AnomalyResult,
        events: List[PrescriptionFlowEvent],
    ) -> AnomalyAttribution:
        """归属跳步异常"""
        actual_actions = [e.action_type for e in events]

        # 找出缺失的环节
        missing = []
        for i, required in enumerate(self.STANDARD_ACTIONS):
            if required not in actual_actions:
                missing.append((i, required))

        if not missing:
            # 跳步但没有明显缺失环节，可能是跨步跳转
            # 找到跨步的位置
            for i in range(len(events) - 1):
                curr_idx = self.STANDARD_ACTIONS.index(events[i].action_type) if events[i].action_type in self.STANDARD_ACTIONS else -1
                next_idx = self.STANDARD_ACTIONS.index(events[i + 1].action_type) if events[i + 1].action_type in self.STANDARD_ACTIONS else -1
                if curr_idx >= 0 and next_idx >= 0 and next_idx - curr_idx > 1:
                    missing.append((i, f"{self.STANDARD_ACTIONS[curr_idx]}->{self.STANDARD_ACTIONS[next_idx]}"))

        # 定位责任环节（缺失环节的前一个环节或跳步发生环节）
        culprit_hop = anomaly.hop_index if anomaly.hop_index is not None else 0
        culprit_action = events[culprit_hop].action_type if culprit_hop < len(events) else None
        culprit_dept = events[culprit_hop].dept if culprit_hop < len(events) else None

        reasoning = f"跳步异常：缺少 {len(missing)} 个必需环节"
        if missing:
            missing_names = [self.ACTION_NAMES.get(m[1], m[1]) for m in missing]
            reasoning = f"跳步异常：缺少 {'、'.join(missing_names)}"

        return AnomalyAttribution(
            prescription_id=anomaly.prescription_id,
            anomaly_type=anomaly.anomaly_type,
            culprit_hop_index=culprit_hop,
            culprit_action=culprit_action,
            culprit_dept=culprit_dept,
            confidence=0.9,
            reasoning=reasoning,
            affected_nodes=list(range(len(events))),
        )

    def _attribute_backflow_anomaly(
        self,
        anomaly: AnomalyResult,
        events: List[PrescriptionFlowEvent],
    ) -> AnomalyAttribution:
        """归属逆流异常"""
        # 找到逆流发生的位置
        backflow_index = anomaly.hop_index if anomaly.hop_index is not None else 0
        culprit_action = events[backflow_index].action_type if backflow_index < len(events) else None
        culprit_dept = events[backflow_index].dept if backflow_index < len(events) else None

        # 统计逆流涉及的节点
        affected_nodes = []
        for i in range(len(events) - 1):
            t1 = self._parse_timestamp(events[i].timestamp)
            t2 = self._parse_timestamp(events[i + 1].timestamp)
            if t2 < t1:
                affected_nodes.extend([i, i + 1])

        reasoning = f"逆流异常：发生在第 {backflow_index + 1} 跳，{self.ACTION_NAMES.get(culprit_action, culprit_action)} 环节时间回退"

        return AnomalyAttribution(
            prescription_id=anomaly.prescription_id,
            anomaly_type=anomaly.anomaly_type,
            culprit_hop_index=backflow_index,
            culprit_action=culprit_action,
            culprit_dept=culprit_dept,
            confidence=1.0,
            reasoning=reasoning,
            affected_nodes=list(set(affected_nodes)),
        )

    def _attribute_timeout_anomaly(
        self,
        anomaly: AnomalyResult,
        events: List[PrescriptionFlowEvent],
    ) -> AnomalyAttribution:
        """归属超时异常"""
        timeout_hop = anomaly.hop_index if anomaly.hop_index is not None else 1
        culprit_action = events[timeout_hop].action_type if timeout_hop < len(events) else None
        culprit_dept = events[timeout_hop].dept if timeout_hop < len(events) else None

        duration_ms = events[timeout_hop].duration_ms if timeout_hop < len(events) else 0
        threshold_ms = anomaly.details.get("threshold_ms", 300000) if anomaly.details else 300000

        reasoning = f"超时异常：{self.ACTION_NAMES.get(culprit_action, culprit_action)} 环节耗时 {duration_ms / 1000:.1f}秒（阈值 {threshold_ms / 1000:.0f}秒）"

        return AnomalyAttribution(
            prescription_id=anomaly.prescription_id,
            anomaly_type=anomaly.anomaly_type,
            culprit_hop_index=timeout_hop,
            culprit_action=culprit_action,
            culprit_dept=culprit_dept,
            confidence=0.95,
            reasoning=reasoning,
            affected_nodes=[timeout_hop] if timeout_hop < len(events) else [],
        )

    def _attribute_orphan_anomaly(
        self,
        anomaly: AnomalyResult,
        events: List[PrescriptionFlowEvent],
    ) -> AnomalyAttribution:
        """归属孤立事件异常"""
        culprit_dept = events[0].dept if events else None

        reasoning = f"孤立事件：仅有 {len(events)} 个事件记录，流转不完整"

        return AnomalyAttribution(
            prescription_id=anomaly.prescription_id,
            anomaly_type=anomaly.anomaly_type,
            culprit_hop_index=None,
            culprit_action=None,
            culprit_dept=culprit_dept,
            confidence=0.7,
            reasoning=reasoning,
            affected_nodes=list(range(len(events))),
        )

    def _attribute_statistical_anomaly(
        self,
        anomaly: AnomalyResult,
        events: List[PrescriptionFlowEvent],
    ) -> AnomalyAttribution:
        """归属统计异常"""
        # 统计异常通常由多因素导致，定位最偏离的特征
        sorted_events = sorted(events, key=lambda e: e.timestamp)

        # 计算各环节耗时
        durations = []
        for i in range(1, len(sorted_events)):
            dur = sorted_events[i].duration_ms or 0
            durations.append((i, sorted_events[i].action_type, dur))

        # 找到耗时最长的环节
        if durations:
            max_dur = max(durations, key=lambda x: x[2])
            culprit_hop = max_dur[0]
            culprit_action = max_dur[1]
        else:
            culprit_hop = None
            culprit_action = None

        reasoning = "统计异常：多维特征偏离正常分布，已标记耗时最异常环节"

        return AnomalyAttribution(
            prescription_id=anomaly.prescription_id,
            anomaly_type=anomaly.anomaly_type,
            culprit_hop_index=culprit_hop,
            culprit_action=culprit_action,
            culprit_dept=anomaly.dept,
            confidence=0.6,
            reasoning=reasoning,
            affected_nodes=list(range(len(events))),
        )

    def compute_anomaly_contribution(
        self,
        anomaly: AnomalyResult,
        attribution: AnomalyAttribution,
        global_stats: Dict[str, Any],
    ) -> AnomalyContribution:
        """
        计算异常贡献度

        Args:
            anomaly: 异常检测结果
            attribution: 异常归属结果
            global_stats: 全局统计数据

        Returns:
            AnomalyContribution: 异常贡献度
        """
        # 计算与全局平均的比较
        action_avgs = global_stats.get("action_avgs", {})

        if attribution.culprit_action and attribution.culprit_action in action_avgs:
            avg_duration = action_avgs[attribution.culprit_action]
            actual_duration = 0

            if attribution.culprit_hop_index is not None:
                # 从全局统计中获取实际值
                pass

            # 贡献度 = 实际值 / (平均值 + 标准差)
            compared_to_avg = actual_duration / avg_duration if avg_duration > 0 else 1.0
        else:
            compared_to_avg = anomaly.severity

        # 科室百分位（在同类型异常中的排名）
        dept_percentile = 0.5  # 默认中等

        contribution_score = min(1.0, anomaly.severity * attribution.confidence)

        return AnomalyContribution(
            prescription_id=anomaly.prescription_id,
            anomaly_type=anomaly.anomaly_type,
            contribution_score=contribution_score,
            compared_to_global_avg=compared_to_avg,
            dept_percentile=dept_percentile,
        )

    def identify_culprit_dept(
        self,
        flows: List[List[PrescriptionFlowEvent]],
        anomaly: AnomalyResult,
        attribution: AnomalyAttribution,
    ) -> str:
        """
        识别责任科室

        Args:
            flows: 所有处方流转数据
            anomaly: 异常检测结果
            attribution: 异常归属结果

        Returns:
            str: 责任科室名称
        """
        # 如果归属分析已经确定了科室，直接返回
        if attribution.culprit_dept:
            return attribution.culprit_dept

        # 否则，根据异常类型和事件分析推断
        # 获取该异常处方的事件
        target_flows = [f for f in flows if f and f[0].prescription_id == anomaly.prescription_id]
        if not target_flows:
            return "未知"

        events = target_flows[0]

        # 统计各科室在异常中的出现频率
        dept_counts = defaultdict(int)
        for event in events:
            if attribution.culprit_hop_index is not None:
                idx = events.index(event)
                if idx == attribution.culprit_hop_index or idx == attribution.culprit_hop_index + 1:
                    dept_counts[event.dept] += 1
            else:
                dept_counts[event.dept] += 1

        if dept_counts:
            return max(dept_counts.items(), key=lambda x: x[1])[0]

        return events[0].dept if events else "未知"

    def cluster_anomalies_by_type(
        self,
        anomalies: List[AnomalyResult],
    ) -> Dict[str, List[AnomalyResult]]:
        """
        按类型聚类异常

        Args:
            anomalies: 异常列表

        Returns:
            dict: {anomaly_type: [anomaly_results]}
        """
        clusters = defaultdict(list)

        for anomaly in anomalies:
            clusters[anomaly.anomaly_type].append(anomaly)

        return dict(clusters)

    def generate_actionable_insights(
        self,
        anomalies: List[AnomalyResult],
        flows: List[List[PrescriptionFlowEvent]],
        global_stats: Dict[str, Any],
    ) -> List[ActionableInsight]:
        """
        生成可操作的改进建议

        Args:
            anomalies: 异常列表
            flows: 所有处方流转数据
            global_stats: 全局统计数据

        Returns:
            list: 可操作的改进建议列表
        """
        insights = []

        # 按类型聚类异常
        clusters = self.cluster_anomalies_by_type(anomalies)

        # 分析跳步异常
        if "SKIP" in clusters:
            skip_anomalies = clusters["SKIP"]
            insight = self._analyze_skip_insight(skip_anomalies, flows)
            if insight:
                insights.append(insight)

        # 分析逆流异常
        if "BACKFLOW" in clusters:
            backflow_anomalies = clusters["BACKFLOW"]
            insight = self._analyze_backflow_insight(backflow_anomalies, flows)
            if insight:
                insights.append(insight)

        # 分析超时异常
        if "TIMEOUT" in clusters:
            timeout_anomalies = clusters["TIMEOUT"]
            insight = self._analyze_timeout_insight(timeout_anomalies, flows, global_stats)
            if insight:
                insights.append(insight)

        # 分析总流转超时
        if "TOTAL_TIMEOUT" in clusters:
            total_timeout_anomalies = clusters["TOTAL_TIMEOUT"]
            insight = self._analyze_total_timeout_insight(total_timeout_anomalies, flows, global_stats)
            if insight:
                insights.append(insight)

        # 分析孤立事件
        if "ORPHAN" in clusters:
            orphan_anomalies = clusters["ORPHAN"]
            insight = self._analyze_orphan_insight(orphan_anomalies, flows)
            if insight:
                insights.append(insight)

        # 分析统计异常
        if "STATISTICAL" in clusters:
            stat_anomalies = clusters["STATISTICAL"]
            insight = self._analyze_statistical_insight(stat_anomalies, flows)
            if insight:
                insights.append(insight)

        return insights

    def _analyze_skip_insight(
        self,
        skip_anomalies: List[AnomalyResult],
        flows: List[List[PrescriptionFlowEvent]],
    ) -> Optional[ActionableInsight]:
        """分析跳步异常并生成建议"""
        if not skip_anomalies:
            return None

        # 统计缺失的环节
        missing_actions = defaultdict(int)
        for anomaly in skip_anomalies:
            details = anomaly.details or {}
            for missing in details.get("missing_actions", []):
                missing_actions[missing] += 1

        if not missing_actions:
            return None

        most_common_missing = max(missing_actions.items(), key=lambda x: x[1])
        missing_action_name = self.ACTION_NAMES.get(most_common_missing[0], most_common_missing[0])

        # 确定目标环节
        target_hop_map = {
            ActionType.PHARMACY_RECEIVED.value: "药房接收",
            ActionType.CHARGED.value: "收费窗口",
            ActionType.DISPENSED.value: "发药窗口",
        }

        return ActionableInsight(
            insight_type="PROCESS_OPTIMIZATION",
            target_dept=None,
            target_hop=missing_action_name,
            priority=2,
            severity_impact=sum(a.severity for a in skip_anomalies) / len(skip_anomalies),
            affected_prescriptions=len(skip_anomalies),
            description=f"跳步异常：{len(skip_anomalies)} 张处方缺少 {missing_action_name} 环节，占比 {most_common_missing[1] / len(skip_anomalies) * 100:.1f}%",
            recommended_action=f"检查 {missing_action_name} 环节的 HIS 接口是否正常，建议在开方后强制校验后续环节完成状态",
            expected_improvement="减少因环节缺失导致的处方流转失败，提升药品发放准确性",
        )

    def _analyze_backflow_insight(
        self,
        backflow_anomalies: List[AnomalyResult],
        flows: List[List[PrescriptionFlowEvent]],
    ) -> Optional[ActionableInsight]:
        """分析逆流异常并生成建议"""
        if not backflow_anomalies:
            return None

        # 统计涉及的环节
        action_counts = defaultdict(int)
        for anomaly in backflow_anomalies:
            details = anomaly.details or {}
            earlier = details.get("earlier_action", "")
            later = details.get("later_action", "")
            if earlier:
                action_counts[earlier] += 1
            if later:
                action_counts[later] += 1

        return ActionableInsight(
            insight_type="SYSTEM_CONFIG",
            target_dept=None,
            target_hop=None,
            priority=1,  # 逆流是高优先级问题
            severity_impact=1.0,
            affected_prescriptions=len(backflow_anomalies),
            description=f"逆流异常：{len(backflow_anomalies)} 张处方存在时间戳回退，涉及环节包括 {', '.join([self.ACTION_NAMES.get(a, a) for a in action_counts.keys()])}",
            recommended_action="检查服务器时间同步配置，确保各环节工作站时钟一致；审查 HIS 系统时间戳写入逻辑",
            expected_improvement="消除因时钟问题导致的流转数据异常，确保对账和追溯准确性",
        )

    def _analyze_timeout_insight(
        self,
        timeout_anomalies: List[AnomalyResult],
        flows: List[List[PrescriptionFlowEvent]],
        global_stats: Dict[str, Any],
    ) -> Optional[ActionableInsight]:
        """分析超时异常并生成建议"""
        if not timeout_anomalies:
            return None

        # 统计超时环节分布
        action_counts = defaultdict(int)
        total_extra_time = 0

        for anomaly in timeout_anomalies:
            details = anomaly.details or {}
            action = details.get("action", "")
            duration = details.get("duration_ms", 0)
            threshold = details.get("threshold_ms", 300000)
            if action:
                action_counts[action] += 1
            total_extra_time += max(0, duration - threshold)

        if not action_counts:
            return None

        most_common_action = max(action_counts.items(), key=lambda x: x[1])
        action_name = self.ACTION_NAMES.get(most_common_action[0], most_common_action[0])

        avg_extra_time_s = total_extra_time / len(timeout_anomalies) / 1000 if timeout_anomalies else 0

        return ActionableInsight(
            insight_type="PROCESS_OPTIMIZATION",
            target_dept=None,
            target_hop=action_name,
            priority=3,
            severity_impact=sum(a.severity for a in timeout_anomalies) / len(timeout_anomalies),
            affected_prescriptions=len(timeout_anomalies),
            description=f"环节超时：{len(timeout_anomalies)} 张处方在 {action_name} 环节超时，平均超出阈值 {avg_extra_time_s:.1f} 秒",
            recommended_action=f"分析 {action_name} 环节瓶颈：优化工作站响应速度、增设服务窗口、或调整工作流程",
            expected_improvement=f"将 {action_name} 环节平均耗时降至阈值以内，提升患者满意度",
        )

    def _analyze_total_timeout_insight(
        self,
        total_timeout_anomalies: List[AnomalyResult],
        flows: List[List[PrescriptionFlowEvent]],
        global_stats: Dict[str, Any],
    ) -> Optional[ActionableInsight]:
        """分析总流转超时并生成建议"""
        if not total_timeout_anomalies:
            return None

        # 计算平均总耗时
        total_durations = []
        for anomaly in total_timeout_anomalies:
            details = anomaly.details or {}
            duration = details.get("total_duration_ms", 0)
            total_durations.append(duration)

        avg_duration_min = np.mean(total_durations) / 60000 if total_durations else 0
        max_duration_min = max(total_durations) / 60000 if total_durations else 0

        return ActionableInsight(
            insight_type="MONITORING",
            target_dept=None,
            target_hop=None,
            priority=3,
            severity_impact=sum(a.severity for a in total_timeout_anomalies) / len(total_timeout_anomalies),
            affected_prescriptions=len(total_timeout_anomalies),
            description=f"总流转超时：{len(total_timeout_anomalies)} 张处方总流转时间超过阈值，平均 {avg_duration_min:.1f} 分钟，最长 {max_duration_min:.1f} 分钟",
            recommended_action="建议增设流转监控告警，针对超长耗时处方及时干预；同时优化各环节衔接，减少等待时间",
            expected_improvement="将处方总流转时间控制在合理范围内，提升整体运转效率",
        )

    def _analyze_orphan_insight(
        self,
        orphan_anomalies: List[AnomalyResult],
        flows: List[List[PrescriptionFlowEvent]],
    ) -> Optional[ActionableInsight]:
        """分析孤立事件异常并生成建议"""
        if not orphan_anomalies:
            return None

        return ActionableInsight(
            insight_type="MONITORING",
            target_dept=None,
            target_hop=None,
            priority=4,
            severity_impact=sum(a.severity for a in orphan_anomalies) / len(orphan_anomalies),
            affected_prescriptions=len(orphan_anomalies),
            description=f"孤立事件：{len(orphan_anomalies)} 张处方记录不完整，仅有少量事件",
            recommended_action="检查 HIS 系统日志，确认数据写入是否完整；核实网络传输是否存在丢包",
            expected_improvement="提升数据采集完整性，确保每张处方都有完整的流转记录",
        )

    def _analyze_statistical_insight(
        self,
        stat_anomalies: List[AnomalyResult],
        flows: List[List[PrescriptionFlowEvent]],
    ) -> Optional[ActionableInsight]:
        """分析统计异常并生成建议"""
        if not stat_anomalies:
            return None

        return ActionableInsight(
            insight_type="MONITORING",
            target_dept=None,
            target_hop=None,
            priority=3,
            severity_impact=sum(a.severity for a in stat_anomalies) / len(stat_anomalies),
            affected_prescriptions=len(stat_anomalies),
            description=f"统计异常：{len(stat_anomalies)} 张处方多维特征偏离正常分布",
            recommended_action="进一步分析具体偏离维度，建议使用更细粒度的科室指纹进行对比，定位异常根源",
            expected_improvement="识别潜在的流程异常模式，预防系统性问题的发生",
        )

    def prioritize_insights(
        self,
        insights: List[ActionableInsight],
    ) -> List[ActionableInsight]:
        """
        按影响程度排序改进建议

        Args:
            insights: 改进建议列表

        Returns:
            list: 排序后的建议列表（优先级从高到低）
        """
        # 排序因子：priority（越小越高）、severity_impact（越大越高）、affected_prescriptions（越多越高）
        def sort_key(insight: ActionableInsight) -> Tuple[int, float, int]:
            # priority: 越小优先级越高，所以取负
            # severity_impact: 越大影响越大
            # affected_prescriptions: 越多影响越大
            return (insight.priority, -insight.severity_impact, -insight.affected_prescriptions)

        return sorted(insights, key=sort_key)

    def analyze_root_cause(
        self,
        anomalies: List[AnomalyResult],
        flows: List[List[PrescriptionFlowEvent]],
        global_stats: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        综合根因分析

        Args:
            anomalies: 异常列表
            flows: 所有处方流转数据
            global_stats: 全局统计数据

        Returns:
            dict: 根因分析结果汇总
        """
        results = {
            "total_anomalies": len(anomalies),
            "attributions": [],
            "contributions": [],
            "culprit_depts": defaultdict(int),
            "clustered_anomalies": self.cluster_anomalies_by_type(anomalies),
            "insights": [],
        }

        # 对每个异常进行归属分析
        for anomaly in anomalies:
            # 获取对应的事件
            target_flows = [f for f in flows if f and f[0].prescription_id == anomaly.prescription_id]
            events = target_flows[0] if target_flows else []

            # 归属分析
            attribution = self.attribute_anomaly(anomaly, events)
            results["attributions"].append(attribution)

            # 贡献度计算
            contribution = self.compute_anomaly_contribution(anomaly, attribution, global_stats)
            results["contributions"].append(contribution)

            # 责任科室统计
            culprit_dept = self.identify_culprit_dept(flows, anomaly, attribution)
            results["culprit_depts"][culprit_dept] += 1

        # 生成可操作的建议
        insights = self.generate_actionable_insights(anomalies, flows, global_stats)
        results["insights"] = insights

        # 优先级排序
        results["prioritized_insights"] = self.prioritize_insights(insights)

        return results
