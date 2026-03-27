"""
数据模拟器：生成符合真实HIS格式的门诊处方流转日志
"""

import csv
import random
import uuid
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum


class ActionType(Enum):
    """处方流转动作类型"""
    PRESCRIBED = "PRESCRIBED"          # 诊间开方
    CHARGED = "CHARGED"                # 收费
    PHARMACY_RECEIVED = "PHARMACY_RECEIVED"  # 药房接收
    DISPENSED = "DISPENSED"            # 发药
    SIGNED = "SIGNED"                  # 签收


class NodeType(Enum):
    """流转节点类型"""
    DOCTOR_STATION = "DOCTOR_STATION"  # 诊间
    CHARGE_WINDOW = "CHARGE_WINDOW"    # 收费窗口
    PHARMACY = "PHARMACY"              # 药房
    PATIENT = "PATIENT"                # 患者（取药完成）


@dataclass
class PrescriptionFlowEvent:
    """单条处方流转事件"""
    prescription_id: str
    patient_id: str
    dept: str
    action_type: str
    timestamp: str
    duration_ms: int = 0

    def to_dict(self) -> dict:
        return {
            "prescription_id": self.prescription_id,
            "patient_id": self.patient_id,
            "dept": self.dept,
            "action_type": self.action_type,
            "timestamp": self.timestamp,
            "duration_ms": self.duration_ms,
        }


@dataclass
class PrescriptionFlowGraph:
    """单张处方完整流转图"""
    prescription_id: str
    events: List[PrescriptionFlowEvent]
    hops: int = 0
    total_duration_ms: int = 0
    dept_path: List[str] = field(default_factory=list)


# 科室配置：不同科室有不同的正常流转参数
DEPT_CONFIGS = {
    "妇儿科": {
        "avg_charge_duration": 45000,
        "avg_pharmacy_duration": 120000,
        "avg_dispense_duration": 60000,
        "skip_probability": 0.08,
    },
    "慢病科": {
        "avg_charge_duration": 60000,
        "avg_pharmacy_duration": 180000,
        "avg_dispense_duration": 90000,
        "skip_probability": 0.05,
    },
    "急诊": {
        "avg_charge_duration": 30000,
        "avg_pharmacy_duration": 90000,
        "avg_dispense_duration": 45000,
        "skip_probability": 0.12,
    },
    "内科": {
        "avg_charge_duration": 50000,
        "avg_pharmacy_duration": 150000,
        "avg_dispense_duration": 75000,
        "skip_probability": 0.06,
    },
    "外科": {
        "avg_charge_duration": 55000,
        "avg_pharmacy_duration": 140000,
        "avg_dispense_duration": 80000,
        "skip_probability": 0.07,
    },
    "中医科": {
        "avg_charge_duration": 70000,
        "avg_pharmacy_duration": 200000,
        "avg_dispense_duration": 100000,
        "skip_probability": 0.04,
    },
}

DEPT_NAMES = list(DEPT_CONFIGS.keys())


class PrescriptionSimulator:
    """处方流转数据模拟器"""

    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)

    def _generate_prescription_id(self) -> str:
        """生成处方ID"""
        return f"RX-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

    def _generate_patient_id(self) -> str:
        """生成患者ID"""
        return f"P-{random.randint(100000, 999999)}"

    def _add_time_variance(self, base_ms: int, variance_ratio: float = 0.3) -> int:
        """添加时间波动"""
        variance = base_ms * variance_ratio
        return int(base_ms + random.uniform(-variance, variance))

    def _generate_timestamp(self, base_time: datetime, offset_ms: int) -> str:
        """生成带偏移的时间戳"""
        delta = timedelta(milliseconds=offset_ms)
        return (base_time + delta).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

    def generate_normal_flow(
        self,
        prescription_id: str,
        patient_id: str,
        dept: str,
        base_time: datetime,
    ) -> List[PrescriptionFlowEvent]:
        """生成正常流转路径"""
        config = DEPT_CONFIGS.get(dept, DEPT_CONFIGS["内科"])
        events = []

        # 1. 诊间开方
        prescribed_time = base_time
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.PRESCRIBED.value,
            timestamp=self._generate_timestamp(prescribed_time, 0),
            duration_ms=0,
        ))

        # 2. 收费
        charge_duration = self._add_time_variance(config["avg_charge_duration"])
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.CHARGED.value,
            timestamp=self._generate_timestamp(prescribed_time, charge_duration),
            duration_ms=charge_duration,
        ))

        # 3. 药房接收
        pharmacy_receive_duration = self._add_time_variance(config["avg_pharmacy_duration"])
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.PHARMACY_RECEIVED.value,
            timestamp=self._generate_timestamp(prescribed_time, charge_duration + pharmacy_receive_duration),
            duration_ms=pharmacy_receive_duration,
        ))

        # 4. 发药
        dispense_duration = self._add_time_variance(config["avg_dispense_duration"])
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.DISPENSED.value,
            timestamp=self._generate_timestamp(prescribed_time, charge_duration + pharmacy_receive_duration + dispense_duration),
            duration_ms=dispense_duration,
        ))

        # 5. 签收
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.SIGNED.value,
            timestamp=self._generate_timestamp(prescribed_time, charge_duration + pharmacy_receive_duration + dispense_duration + 30000),
            duration_ms=30000,
        ))

        return events

    def generate_anomaly_skip(
        self,
        prescription_id: str,
        patient_id: str,
        dept: str,
        base_time: datetime,
        skip_step: str = "PHARMACY_RECEIVED",
    ) -> List[PrescriptionFlowEvent]:
        """生成跳步异常（跳过某个环节）"""
        config = DEPT_CONFIGS.get(dept, DEPT_CONFIGS["内科"])
        events = []

        # 1. 诊间开方
        prescribed_time = base_time
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.PRESCRIBED.value,
            timestamp=self._generate_timestamp(prescribed_time, 0),
            duration_ms=0,
        ))

        # 2. 收费
        charge_duration = self._add_time_variance(config["avg_charge_duration"])

        if skip_step != "CHARGED":
            events.append(PrescriptionFlowEvent(
                prescription_id=prescription_id,
                patient_id=patient_id,
                dept=dept,
                action_type=ActionType.CHARGED.value,
                timestamp=self._generate_timestamp(prescribed_time, charge_duration),
                duration_ms=charge_duration,
            ))

        # 3. 直接跳到发药（跳过药房接收）
        if skip_step == "PHARMACY_RECEIVED":
            dispense_duration = self._add_time_variance(config["avg_dispense_duration"])
            events.append(PrescriptionFlowEvent(
                prescription_id=prescription_id,
                patient_id=patient_id,
                dept=dept,
                action_type=ActionType.DISPENSED.value,
                timestamp=self._generate_timestamp(prescribed_time, charge_duration + dispense_duration),
                duration_ms=dispense_duration,
            ))
        else:
            pharmacy_receive_duration = self._add_time_variance(config["avg_pharmacy_duration"])
            dispense_duration = self._add_time_variance(config["avg_dispense_duration"])
            events.append(PrescriptionFlowEvent(
                prescription_id=prescription_id,
                patient_id=patient_id,
                dept=dept,
                action_type=ActionType.PHARMACY_RECEIVED.value,
                timestamp=self._generate_timestamp(prescribed_time, charge_duration + pharmacy_receive_duration),
                duration_ms=pharmacy_receive_duration,
            ))
            events.append(PrescriptionFlowEvent(
                prescription_id=prescription_id,
                patient_id=patient_id,
                dept=dept,
                action_type=ActionType.DISPENSED.value,
                timestamp=self._generate_timestamp(prescribed_time, charge_duration + pharmacy_receive_duration + dispense_duration),
                duration_ms=dispense_duration,
            ))

        # 4. 签收
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.SIGNED.value,
            timestamp=self._generate_timestamp(prescribed_time, charge_duration * 2 + 60000),
            duration_ms=30000,
        ))

        return events

    def generate_anomaly_delay(
        self,
        prescription_id: str,
        patient_id: str,
        dept: str,
        base_time: datetime,
        delay_step: str = "PHARMACY_RECEIVED",
        delay_multiplier: float = 10.0,
    ) -> List[PrescriptionFlowEvent]:
        """生成超时停留异常（某环节耗时异常长）"""
        config = DEPT_CONFIGS.get(dept, DEPT_CONFIGS["内科"])
        events = []

        # 1. 诊间开方
        prescribed_time = base_time
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.PRESCRIBED.value,
            timestamp=self._generate_timestamp(prescribed_time, 0),
            duration_ms=0,
        ))

        # 2. 收费
        charge_duration = self._add_time_variance(config["avg_charge_duration"])
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.CHARGED.value,
            timestamp=self._generate_timestamp(prescribed_time, charge_duration),
            duration_ms=charge_duration,
        ))

        # 3. 药房接收（延迟）
        base_pharmacy_duration = self._add_time_variance(config["avg_pharmacy_duration"])
        pharmacy_receive_duration = int(base_pharmacy_duration * delay_multiplier)
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.PHARMACY_RECEIVED.value,
            timestamp=self._generate_timestamp(prescribed_time, charge_duration + pharmacy_receive_duration),
            duration_ms=pharmacy_receive_duration,
        ))

        # 4. 发药
        dispense_duration = self._add_time_variance(config["avg_dispense_duration"])
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.DISPENSED.value,
            timestamp=self._generate_timestamp(prescribed_time, charge_duration + pharmacy_receive_duration + dispense_duration),
            duration_ms=dispense_duration,
        ))

        # 5. 签收
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.SIGNED.value,
            timestamp=self._generate_timestamp(prescribed_time, charge_duration + pharmacy_receive_duration + dispense_duration + 30000),
            duration_ms=30000,
        ))

        return events

    def generate_anomaly_backflow(
        self,
        prescription_id: str,
        patient_id: str,
        dept: str,
        base_time: datetime,
    ) -> List[PrescriptionFlowEvent]:
        """生成逆流异常（时间戳违反顺序）"""
        config = DEPT_CONFIGS.get(dept, DEPT_CONFIGS["内科"])
        events = []

        # 1. 诊间开方
        prescribed_time = base_time
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.PRESCRIBED.value,
            timestamp=self._generate_timestamp(prescribed_time, 0),
            duration_ms=0,
        ))

        # 2. 收费
        charge_duration = self._add_time_variance(config["avg_charge_duration"])
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.CHARGED.value,
            timestamp=self._generate_timestamp(prescribed_time, charge_duration),
            duration_ms=charge_duration,
        ))

        # 3. 药房接收
        pharmacy_receive_duration = self._add_time_variance(config["avg_pharmacy_duration"])
        pharmacy_time = charge_duration + pharmacy_receive_duration
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.PHARMACY_RECEIVED.value,
            timestamp=self._generate_timestamp(prescribed_time, pharmacy_time),
            duration_ms=pharmacy_receive_duration,
        ))

        # 4. 发药（但时间戳早于药房接收 - 逆流）
        dispense_duration = self._add_time_variance(config["avg_dispense_duration"])
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.DISPENSED.value,
            timestamp=self._generate_timestamp(prescribed_time, pharmacy_time - dispense_duration),  # 逆流
            duration_ms=dispense_duration,
        ))

        # 5. 签收
        events.append(PrescriptionFlowEvent(
            prescription_id=prescription_id,
            patient_id=patient_id,
            dept=dept,
            action_type=ActionType.SIGNED.value,
            timestamp=self._generate_timestamp(prescribed_time, pharmacy_time + 30000),
            duration_ms=30000,
        ))

        return events

    def generate_flows(
        self,
        count: int = 500,
        anomaly_rate: float = 0.12,
    ) -> List[List[PrescriptionFlowEvent]]:
        """生成批量处方流转数据"""
        flows = []
        base_date = datetime(2026, 3, 20, 8, 0, 0)

        normal_count = int(count * (1 - anomaly_rate))
        anomaly_count = count - normal_count

        # 生成正常流转
        for i in range(normal_count):
            prescription_id = self._generate_prescription_id()
            patient_id = self._generate_patient_id()
            dept = random.choice(DEPT_NAMES)
            base_time = base_date + timedelta(minutes=i * 2, seconds=random.randint(0, 59))
            events = self.generate_normal_flow(prescription_id, patient_id, dept, base_time)
            flows.append(events)

        # 生成异常流转
        anomaly_types = ["skip", "delay", "backflow"]
        skip_count = int(anomaly_count * 0.4)
        delay_count = int(anomaly_count * 0.4)
        backflow_count = anomaly_count - skip_count - delay_count

        for i in range(skip_count):
            prescription_id = self._generate_prescription_id()
            patient_id = self._generate_patient_id()
            dept = random.choice(DEPT_NAMES)
            base_time = base_date + timedelta(minutes=(normal_count + i) * 2, seconds=random.randint(0, 59))
            events = self.generate_anomaly_skip(
                prescription_id, patient_id, dept, base_time,
                skip_step=random.choice(["PHARMACY_RECEIVED", "CHARGED"])
            )
            flows.append(events)

        for i in range(delay_count):
            prescription_id = self._generate_prescription_id()
            patient_id = self._generate_patient_id()
            dept = random.choice(DEPT_NAMES)
            base_time = base_date + timedelta(minutes=(normal_count + skip_count + i) * 2, seconds=random.randint(0, 59))
            events = self.generate_anomaly_delay(
                prescription_id, patient_id, dept, base_time,
                delay_step="PHARMACY_RECEIVED",
                delay_multiplier=random.uniform(8.0, 15.0)
            )
            flows.append(events)

        for i in range(backflow_count):
            prescription_id = self._generate_prescription_id()
            patient_id = self._generate_patient_id()
            dept = random.choice(DEPT_NAMES)
            base_time = base_date + timedelta(minutes=(normal_count + skip_count + delay_count + i) * 2, seconds=random.randint(0, 59))
            events = self.generate_anomaly_backflow(prescription_id, patient_id, dept, base_time)
            flows.append(events)

        # 打乱顺序
        random.shuffle(flows)
        return flows

    def save_to_csv(self, flows: List[List[PrescriptionFlowEvent]], output_path: str):
        """保存到CSV文件"""
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "prescription_id", "patient_id", "dept",
                "action_type", "timestamp", "duration_ms"
            ])
            for flow in flows:
                for event in flow:
                    writer.writerow([
                        event.prescription_id,
                        event.patient_id,
                        event.dept,
                        event.action_type,
                        event.timestamp,
                        event.duration_ms,
                    ])


def main():
    """命令行入口"""
    import argparse
    parser = argparse.ArgumentParser(description="生成模拟处方流转数据")
    parser.add_argument("--output", "-o", default="data/sample_flows.csv", help="输出文件路径")
    parser.add_argument("--count", "-c", type=int, default=500, help="生成处方数量")
    parser.add_argument("--anomaly-rate", "-r", type=float, default=0.12, help="异常比例")
    args = parser.parse_args()

    simulator = PrescriptionSimulator(seed=42)
    flows = simulator.generate_flows(count=args.count, anomaly_rate=args.anomaly_rate)
    simulator.save_to_csv(flows, args.output)
    print(f"已生成 {len(flows)} 条处方流转记录（含 {int(len(flows) * args.anomaly_rate)} 条异常）")
    print(f"数据已保存到: {args.output}")


if __name__ == "__main__":
    main()
