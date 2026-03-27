"""
门诊处方流转数据模型
Prescription Flow Data Models
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


class ActionType(str, Enum):
    """处方流转动作类型枚举"""
    PRESCRIBED = "PRESCRIBED"           # 诊间开方
    CHARGED = "CHARGED"                 # 收费
    PHARMACY_RECEIVED = "PHARMACY_RECEIVED"  # 药房接收
    DISPENSED = "DISPENSED"             # 发药
    SIGNED = "SIGNED"                   # 签收


class NodeType(str, Enum):
    """流转节点类型枚举"""
    DOCTOR_STATION = "DOCTOR_STATION"   # 诊间
    CHARGE_WINDOW = "CHARGE_WINDOW"     # 收费窗口
    PHARMACY = "PHARMACY"               # 药房
    PATIENT = "PATIENT"                 # 患者


# 标准的处方流转顺序（正常流程）
STANDARD_FLOW_SEQUENCE: List[ActionType] = [
    ActionType.PRESCRIBED,
    ActionType.CHARGED,
    ActionType.PHARMACY_RECEIVED,
    ActionType.DISPENSED,
    ActionType.SIGNED,
]


@dataclass
class PrescriptionFlowEvent:
    """
    单个处方流转事件

    Attributes:
        prescription_id: 处方ID
        patient_id: 患者ID
        dept: 科室名称
        action_type: 动作类型
        timestamp: 事件时间戳
        duration_ms: 该步骤耗时（毫秒）
    """
    prescription_id: str
    patient_id: str
    dept: str
    action_type: ActionType
    timestamp: datetime
    duration_ms: Optional[int] = None

    def __post_init__(self):
        """类型安全处理"""
        if isinstance(self.action_type, str):
            self.action_type = ActionType(self.action_type)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "prescription_id": self.prescription_id,
            "patient_id": self.patient_id,
            "dept": self.dept,
            "action_type": self.action_type.value,
            "timestamp": self.timestamp.isoformat(),
            "duration_ms": self.duration_ms,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PrescriptionFlowEvent":
        """从字典创建"""
        data = data.copy()
        if isinstance(data["timestamp"], str):
            data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        return cls(**data)


@dataclass
class PrescriptionFlowGraph:
    """
    处方完整流转图

    Attributes:
        prescription_id: 处方ID
        events: 流转事件列表（按时间排序）
        hops: 跳数（流转环节数）
        total_duration_ms: 总流转时长（毫秒）
        dept_path: 科室路径
    """
    prescription_id: str
    events: List[PrescriptionFlowEvent] = field(default_factory=list)
    hops: int = 0
    total_duration_ms: int = 0
    dept_path: List[str] = field(default_factory=list)

    def __post_init__(self):
        """计算派生属性"""
        if self.events and self.hops == 0:
            self.hops = len(self.events)
        if self.events and not self.dept_path:
            self.dept_path = [e.dept for e in self.events]
        if self.events and self.total_duration_ms == 0:
            self.total_duration_ms = sum(
                e.duration_ms or 0 for e in self.events
            )

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "prescription_id": self.prescription_id,
            "events": [e.to_dict() for e in self.events],
            "hops": self.hops,
            "total_duration_ms": self.total_duration_ms,
            "dept_path": self.dept_path,
        }

    @classmethod
    def from_events(cls, prescription_id: str, events: List[PrescriptionFlowEvent]) -> "PrescriptionFlowGraph":
        """从事件列表创建流转图"""
        graph = cls(prescription_id=prescription_id, events=sorted(events, key=lambda e: e.timestamp))
        return graph


@dataclass
class AnomalyResult:
    """
    异常检测结果

    Attributes:
        prescription_id: 处方ID
        anomaly_type: 异常类型（SKIP/BACKFLOW/TIMEOUT/ORPHAN）
        severity: 严重程度（1-5，5最严重）
        description: 异常描述
        affected_step: 受影响的环节
        contribution_score: 贡献度得分
        recommended_action: 建议操作
    """
    prescription_id: str
    anomaly_type: str
    severity: int
    description: str
    affected_step: Optional[str] = None
    contribution_score: float = 0.0
    recommended_action: Optional[str] = None

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "prescription_id": self.prescription_id,
            "anomaly_type": self.anomaly_type,
            "severity": self.severity,
            "description": self.description,
            "affected_step": self.affected_step,
            "contribution_score": self.contribution_score,
            "recommended_action": self.recommended_action,
        }


@dataclass
class Report:
    """
    分析报告

    Attributes:
        total_prescriptions: 总处方数
        anomaly_count: 异常数
        anomaly_rate: 异常率
        anomalies: 异常列表
        summary: 汇总信息
        generated_at: 生成时间
    """
    total_prescriptions: int
    anomaly_count: int
    anomaly_rate: float
    anomalies: List[AnomalyResult] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    generated_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "total_prescriptions": self.total_prescriptions,
            "anomaly_count": self.anomaly_count,
            "anomaly_rate": self.anomaly_rate,
            "anomalies": [a.to_dict() for a in self.anomalies],
            "summary": self.summary,
            "generated_at": self.generated_at.isoformat(),
        }


# 异常类型常量
class AnomalyType(str, Enum):
    """异常类型枚举"""
    SKIP = "SKIP"                       # 跳步异常
    BACKFLOW = "BACKFLOW"               # 逆流异常
    TIMEOUT = "TIMEOUT"                 # 超时异常
    ORPHAN = "ORPHAN"                   # 孤立事件
    TOTAL_TIMEOUT = "TOTAL_TIMEOUT"     # 总流转超时


# 默认超时阈值（毫秒）
DEFAULT_HOP_TIMEOUT_MS: int = 30 * 60 * 1000  # 单环节30分钟
DEFAULT_TOTAL_TIMEOUT_MS: int = 2 * 60 * 60 * 1000  # 总流转2小时
