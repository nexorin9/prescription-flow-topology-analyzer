"""
门诊处方流转拓扑异常检测器
Prescription Flow Topology Analyzer

追踪门诊处方从诊间开方→收费→药房→取药的全流程，
构建流转拓扑图，检测异常流转路径。
"""

from .models import (
    ActionType,
    NodeType,
    AnomalyType,
    PrescriptionFlowEvent,
    PrescriptionFlowGraph,
    AnomalyResult,
    Report,
    STANDARD_FLOW_SEQUENCE,
    DEFAULT_HOP_TIMEOUT_MS,
    DEFAULT_TOTAL_TIMEOUT_MS,
)
from .visualizer import AsciiTopologyVisualizer
from .report_exporter import ReportExporter, ReportMetadata, AnomalyDetailSection

__version__ = "0.1.0"
__author__ = "ChaosForge"

__all__ = [
    "ActionType",
    "NodeType",
    "AnomalyType",
    "PrescriptionFlowEvent",
    "PrescriptionFlowGraph",
    "AnomalyResult",
    "Report",
    "STANDARD_FLOW_SEQUENCE",
    "DEFAULT_HOP_TIMEOUT_MS",
    "DEFAULT_TOTAL_TIMEOUT_MS",
    "AsciiTopologyVisualizer",
    "ReportExporter",
    "ReportMetadata",
    "AnomalyDetailSection",
]
