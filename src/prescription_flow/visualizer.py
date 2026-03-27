"""
流转路径可视化：ASCII 拓扑图、时间线、柱状图
"""

from typing import List, Dict, Tuple, Optional
from collections import defaultdict

from .data_simulator import PrescriptionFlowEvent, ActionType
from .anomaly_detector import AnomalyResult


# 动作类型中文映射
ACTION_LABELS = {
    ActionType.PRESCRIBED.value: "开方",
    ActionType.CHARGED.value: "收费",
    ActionType.PHARMACY_RECEIVED.value: "药房接收",
    ActionType.DISPENSED.value: "发药",
    ActionType.SIGNED.value: "签收",
}

# 异常标记
ANOMALY_MARKERS = {
    "SKIP": "[跳过]",
    "BACKFLOW": "[逆流]",
    "TIMEOUT": "[超时]",
    "TOTAL_TIMEOUT": "[总超时]",
    "ORPHAN": "[孤立]",
    "STATISTICAL": "[统计异常]",
}


class AsciiTopologyVisualizer:
    """处方流转 ASCII 拓扑可视化"""

    def __init__(self, terminal_width: int = 120):
        self.terminal_width = terminal_width

    def _format_duration(self, ms: int) -> str:
        """格式化时长"""
        if ms < 1000:
            return f"{ms}ms"
        elif ms < 60000:
            return f"{ms/1000:.1f}s"
        else:
            return f"{ms/60000:.1f}min"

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

    def visualize_single_flow(
        self,
        flow: List[PrescriptionFlowEvent],
        show_details: bool = True,
    ) -> str:
        """单张处方的 ASCII 拓扑图"""
        if not flow:
            return "无流转数据"

        sorted_events = sorted(flow, key=lambda e: e.timestamp)

        # 构建节点信息
        nodes = []
        for i, event in enumerate(sorted_events):
            action_label = ACTION_LABELS.get(event.action_type, event.action_type)
            node = f"[{i+1}] {action_label}"
            if show_details:
                node += f" ({event.dept}, {self._format_duration(event.duration_ms)})"
            nodes.append(node)

        # 构建拓扑连线
        lines = []
        lines.append("=" * min(80, self.terminal_width))
        lines.append(f"处方ID: {sorted_events[0].prescription_id}")
        lines.append(f"患者ID: {sorted_events[0].patient_id}")
        lines.append(f"科室: {sorted_events[0].dept}")
        lines.append("-" * min(80, self.terminal_width))

        # 节点
        lines.append("流转路径:")
        for i, node in enumerate(nodes):
            lines.append(f"  {node}")

        lines.append("-" * min(80, self.terminal_width))

        # 拓扑连线图
        lines.append("拓扑结构:")
        if len(nodes) <= 5:
            # 线性拓扑
            flow_str = " → ".join([f"[{i+1}]" for i in range(len(nodes))])
            lines.append(f"  {flow_str}")
            lines.append(f"  {' → '.join([ACTION_LABELS.get(e.action_type, e.action_type) for e in sorted_events])}")
        else:
            # 多行显示
            for i in range(0, len(nodes), 5):
                chunk = nodes[i:i+5]
                lines.append(f"  {' → '.join(chunk)}")

        lines.append("-" * min(80, self.terminal_width))

        # 总耗时
        t_first = self._parse_timestamp(sorted_events[0].timestamp)
        t_last = self._parse_timestamp(sorted_events[-1].timestamp)
        total_ms = max(0, int((t_last - t_first).total_seconds() * 1000))
        lines.append(f"总耗时: {self._format_duration(total_ms)}")
        lines.append(f"环节数: {len(sorted_events)}")

        lines.append("=" * min(80, self.terminal_width))

        return "\n".join(lines)

    def visualize_anomaly_flow(
        self,
        flow: List[PrescriptionFlowEvent],
        anomaly: AnomalyResult,
    ) -> str:
        """异常处方的可视化（标记异常节点/边）"""
        if not flow:
            return "无流转数据"

        sorted_events = sorted(flow, key=lambda e: e.timestamp)

        lines = []
        lines.append("=" * min(80, self.terminal_width))
        lines.append(f"【异常处方】")
        lines.append(f"处方ID: {sorted_events[0].prescription_id}")
        lines.append(f"患者ID: {sorted_events[0].patient_id}")
        lines.append(f"科室: {sorted_events[0].dept}")
        lines.append(f"异常类型: {anomaly.anomaly_type} {ANOMALY_MARKERS.get(anomaly.anomaly_type, '')}")
        lines.append(f"严重程度: {anomaly.severity:.2f}")
        lines.append(f"描述: {anomaly.description}")
        lines.append("-" * min(80, self.terminal_width))

        # 详细事件列表
        lines.append("事件详情:")
        for i, event in enumerate(sorted_events):
            action_label = ACTION_LABELS.get(event.action_type, event.action_type)
            marker = ""
            if anomaly.hop_index is not None:
                if i == anomaly.hop_index or i == anomaly.hop_index + 1:
                    marker = " <-- 异常"
            lines.append(f"  [{i+1}] {action_label}")
            lines.append(f"      时间: {event.timestamp}")
            lines.append(f"      科室: {event.dept}, 耗时: {self._format_duration(event.duration_ms)}")
            if marker:
                lines.append(f"      {marker}")

        lines.append("-" * min(80, self.terminal_width))

        # 拓扑连线图（带异常标记）
        lines.append("拓扑结构:")
        node_labels = []
        for i, event in enumerate(sorted_events):
            action_label = ACTION_LABELS.get(event.action_type, event.action_type)
            node_labels.append(action_label)

        flow_str = " → ".join(node_labels)
        lines.append(f"  {flow_str}")

        # 标记异常位置
        if anomaly.hop_index is not None and anomaly.hop_index < len(sorted_events) - 1:
            arrows = []
            for i in range(len(sorted_events) - 1):
                if i == anomaly.hop_index:
                    arrows.append("^" * 6)
                else:
                    arrows.append(" " * 6)
            lines.append("  " + "".join(arrows))
            lines.append(f"        异常发生在第 {anomaly.hop_index + 1} → {anomaly.hop_index + 2} 跳")

        lines.append("=" * min(80, self.terminal_width))

        return "\n".join(lines)

    def visualize_dept_pattern(
        self,
        flows: List[List[PrescriptionFlowEvent]],
        dept: str,
    ) -> str:
        """科室级典型路径 ASCII 图"""
        if not flows:
            return f"科室 {dept} 无数据"

        # 统计该科室的流转模式
        action_sequences = defaultdict(int)
        hop_counts = defaultdict(int)
        total_durations = []

        for flow in flows:
            sorted_events = sorted(flow, key=lambda e: e.timestamp)
            actions = tuple(e.action_type for e in sorted_events)
            action_sequences[actions] += 1
            hop_counts[len(sorted_events)] += 1

            t_first = self._parse_timestamp(sorted_events[0].timestamp)
            t_last = self._parse_timestamp(sorted_events[-1].timestamp)
            total_ms = max(0, int((t_last - t_first).total_seconds() * 1000))
            total_durations.append(total_ms)

        lines = []
        lines.append("=" * min(80, self.terminal_width))
        lines.append(f"科室: {dept}")
        lines.append(f"处方数: {len(flows)}")
        lines.append("-" * min(80, self.terminal_width))

        # 环节数分布
        lines.append("环节数分布:")
        for hops in sorted(hop_counts.keys()):
            count = hop_counts[hops]
            bar = "█" * int(count / len(flows) * 20)
            lines.append(f"  {hops}环节: {count:3d} ({count/len(flows)*100:5.1f}%) {bar}")

        # 平均总耗时
        if total_durations:
            avg_duration = sum(total_durations) / len(total_durations)
            lines.append(f"\n平均总耗时: {self._format_duration(int(avg_duration))}")

        lines.append("-" * min(80, self.terminal_width))

        # 典型路径（最常见的）
        lines.append("典型流转路径:")
        sorted_sequences = sorted(action_sequences.items(), key=lambda x: x[1], reverse=True)
        for i, (seq, count) in enumerate(sorted_sequences[:3], 1):
            seq_labels = " → ".join([ACTION_LABELS.get(a, a) for a in seq])
            percentage = count / len(flows) * 100
            lines.append(f"  路径{i}: {seq_labels}")
            lines.append(f"        出现次数: {count} ({percentage:.1f}%)")

        lines.append("=" * min(80, self.terminal_width))

        return "\n".join(lines)

    def generate_flow_timeline(
        self,
        flow: List[PrescriptionFlowEvent],
        width: int = 80,
    ) -> str:
        """时间线视角的流转图（横向时间轴）"""
        if not flow:
            return "无流转数据"

        sorted_events = sorted(flow, key=lambda e: e.timestamp)

        # 计算时间范围
        t_first = self._parse_timestamp(sorted_events[0].timestamp)
        t_last = self._parse_timestamp(sorted_events[-1].timestamp)
        total_ms = max(1, int((t_last - t_first).total_seconds() * 1000))

        lines = []
        lines.append("=" * width)
        lines.append(f"处方ID: {sorted_events[0].prescription_id}")
        lines.append("流转时间线")
        lines.append("-" * width)

        # 时间轴头部
        time_marks = ["0%", "25%", "50%", "75%", "100%"]
        lines.append("时间→ " + " " * (width - 10))
        for i, mark in enumerate(time_marks):
            pos = int(width * i / 4) if i > 0 else 8
            lines.append(" " * pos + mark)
        lines.append("-" * width)

        # 事件行
        event_lines = []
        for i, event in enumerate(sorted_events):
            t_event = self._parse_timestamp(event.timestamp)
            elapsed_ms = max(0, int((t_event - t_first).total_seconds() * 1000))
            position = int((elapsed_ms / total_ms) * (width - 20)) if total_ms > 0 else 0

            action_label = ACTION_LABELS.get(event.action_type, event.action_type)
            event_str = f"[{i+1}] {action_label} ({event.dept})"

            # 构建带位置的事件行
            line = " " * (position + 8) + event_str
            event_lines.append((elapsed_ms, line))

        for _, line in sorted(event_lines):
            lines.append(line)

        lines.append("-" * width)

        # 时长信息
        lines.append("各环节耗时:")
        for i, event in enumerate(sorted_events[1:], 1):
            action_label = ACTION_LABELS.get(event.action_type, event.action_type)
            lines.append(f"  [{i}] {action_label}: {self._format_duration(event.duration_ms)}")

        # 总耗时
        lines.append(f"\n总耗时: {self._format_duration(total_ms)}")
        lines.append("=" * width)

        return "\n".join(lines)

    def generate_hop_duration_chart(
        self,
        flow: List[PrescriptionFlowEvent],
        width: int = 60,
    ) -> str:
        """每跳耗时的 ASCII 柱状图"""
        if not flow:
            return "无流转数据"

        sorted_events = sorted(flow, key=lambda e: e.timestamp)

        # 获取各环节耗时（跳过第一个开方环节）
        hop_durations = []
        for i in range(1, len(sorted_events)):
            event = sorted_events[i]
            from_action = sorted_events[i - 1].action_type
            to_action = event.action_type
            hop_durations.append({
                "from": ACTION_LABELS.get(from_action, from_action),
                "to": ACTION_LABELS.get(to_action, to_action),
                "duration_ms": event.duration_ms,
                "from_dept": sorted_events[i - 1].dept,
                "to_dept": event.dept,
            })

        if not hop_durations:
            return "无环节耗时数据"

        # 计算最大值用于归一化
        max_duration = max(h["duration_ms"] for h in hop_durations)
        max_duration = max(max_duration, 1)

        lines = []
        lines.append("=" * width)
        lines.append(f"处方ID: {sorted_events[0].prescription_id}")
        lines.append("各跳耗时柱状图")
        lines.append("-" * width)

        # 绘制柱状图
        max_label_len = max(len(f"{h['from']}→{h['to']}") for h in hop_durations)

        for i, hop in enumerate(hop_durations, 1):
            label = f"{hop['from']}→{hop['to']}"
            bar_len = int((hop["duration_ms"] / max_duration) * (width - max_label_len - 20))
            bar = "█" * bar_len
            duration_str = self._format_duration(hop["duration_ms"])
            lines.append("  {}. {} |{} {}".format(i, label.ljust(max_label_len), bar, duration_str))

        lines.append("-" * width)

        # 统计信息
        durations = [h["duration_ms"] for h in hop_durations]
        avg_duration = sum(durations) / len(durations) if durations else 0
        max_hop = max(hop_durations, key=lambda h: h["duration_ms"])
        min_hop = min(hop_durations, key=lambda h: h["duration_ms"])

        lines.append(f"平均每跳: {self._format_duration(int(avg_duration))}")
        lines.append(f"最长跳: {max_hop['from']}→{max_hop['to']} ({self._format_duration(max_hop['duration_ms'])})")
        lines.append(f"最短跳: {min_hop['from']}→{min_hop['to']} ({self._format_duration(min_hop['duration_ms'])})")

        # 总耗时
        total_ms = sum(durations)
        lines.append(f"\n总耗时: {self._format_duration(total_ms)}")

        lines.append("=" * width)

        return "\n".join(lines)

    def export_to_text(
        self,
        content: str,
        output_path: str,
    ) -> None:
        """导出到文本文件"""
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)

    def generate_multi_flow_comparison(
        self,
        flows: List[List[PrescriptionFlowEvent]],
        top_n: int = 5,
    ) -> str:
        """生成多条处方流转对比图"""
        if not flows:
            return "无流转数据"

        # 按总时长排序
        flow_durations = []
        for i, flow in enumerate(flows[:top_n]):
            sorted_events = sorted(flow, key=lambda e: e.timestamp)
            t_first = self._parse_timestamp(sorted_events[0].timestamp)
            t_last = self._parse_timestamp(sorted_events[-1].timestamp)
            total_ms = max(0, int((t_last - t_first).total_seconds() * 1000))
            flow_durations.append((i, sorted_events, total_ms))

        flow_durations.sort(key=lambda x: x[2], reverse=True)

        lines = []
        lines.append("=" * min(80, self.terminal_width))
        lines.append(f"处方流转对比（Top {len(flow_durations)}）")
        lines.append("-" * min(80, self.terminal_width))

        for rank, (idx, sorted_events, total_ms) in enumerate(flow_durations, 1):
            prescription_id = sorted_events[0].prescription_id
            dept = sorted_events[0].dept
            hops = len(sorted_events)

            # 简化拓扑
            actions = "→".join([ACTION_LABELS.get(e.action_type, e.action_type) for e in sorted_events])

            lines.append(f"[{rank}] {prescription_id}")
            lines.append(f"     科室: {dept} | 环节: {hops} | 总耗时: {self._format_duration(total_ms)}")
            lines.append(f"     路径: {actions}")

        lines.append("=" * min(80, self.terminal_width))

        return "\n".join(lines)