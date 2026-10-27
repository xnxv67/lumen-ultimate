"""
core/hardware_profiler.py
Hardware Profiler для Lumen (Free/Ultimate)

Задачи:
- Определить AMD X3D (3D V-Cache). Привязывать игру/IRQ ТОЛЬКО к ядрам CCD0 с кешем.
- Определить гибрид Intel (P/E). Привязывать игру ТОЛЬКО к P-ядрам, фоновые процессы — к E-ядрам.
- Дать совет по плану электропитания: НЕ форсить "Максимальная производительность" (Ultimate Performance), использовать "Высокая производительность".
- Рекомендовать отключение Core Parking с сохранением C-States (охлаждение/стабильность).
- Сформировать безопасный affinity-mask под interrupt_affinity/game_profiles.
"""

from __future__ import annotations

import os
import re
from typing import Dict, Any, List

try:
    import psutil
except Exception:
    psutil = None

try:
    import wmi
except Exception:
    wmi = None


class HardwareProfiler:
    def __init__(self):
        self.cpu_name = ""
        self.vendor = ""
        self.logical = 0
        self.physical = 0
        self.is_x3d = False
        self.is_intel_hybrid = False
        self.p_cores: List[int] = []
        self.e_cores: List[int] = []
        self.x3d_cores: List[int] = []
        self.recommendations: List[str] = []
        self.affinity_game_mask = 0
        self.affinity_bg_mask = 0
        self.power_plan = "high_performance"

    def analyze(self) -> Dict[str, Any]:
        self._get_cpu_basic()
        self._detect_amd_x3d()
        self._detect_intel_hybrid()
        self._build_affinity()
        self._build_power_recs()
        return self.to_dict()

    def _get_cpu_basic(self):
        try:
            if wmi:
                c = wmi.WMI()
                for cpu in c.Win32_Processor():
                    self.cpu_name = (cpu.Name or "").strip()
                    self.vendor = (cpu.Manufacturer or "").strip()
                    break
        except Exception:
            pass
        try:
            if psutil:
                self.logical = psutil.cpu_count(logical=True) or 0
                self.physical = psutil.cpu_count(logical=False) or self.logical
        except Exception:
            self.logical = os.cpu_count() or 0
            self.physical = self.logical

    def _detect_amd_x3d(self):
        name = self.cpu_name.upper()
        vendor = self.vendor.upper()
        if "AMD" in vendor or "ADVANCED MICRO" in vendor:
            if re.search(r"\b\d{4,5}X3D\b", name) or "3D V-CACHE" in name or "X3D" in name:
                self.is_x3d = True
                self.recommendations.append(
                    "[X3D] Обнаружен AMD с 3D V-Cache. Игра и прерывания привязываются ТОЛЬКО к ядрам с кэшем (CCD0)."
                )
                if self.physical >= 8:
                    self.x3d_cores = list(range(min(8, self.physical // 2)))
                elif self.physical >= 4:
                    self.x3d_cores = list(range(min(6, self.physical)))
                else:
                    self.x3d_cores = list(range(self.physical))

    def _detect_intel_hybrid(self):
        name = self.cpu_name.upper()
        vendor = self.vendor.upper()
        if "INTEL" in vendor:
            if re.search(r"(12|13|14|15|CORE ULTRA|ALDER|RAPTOR|METEOR|ARROW)", name):
                if self.logical > 0 and self.physical > 0 and self.logical != self.physical:
                    self.is_intel_hybrid = True
                    p_count = max(4, self.physical)
                    if p_count >= self.logical:
                        p_count = max(4, self.logical // 2)
                    self.p_cores = list(range(min(p_count, self.logical)))
                    self.e_cores = list(range(len(self.p_cores), self.logical)) if len(self.p_cores) < self.logical else []
                    self.recommendations.append(
                        "[INTEL P/E] Гибридная архитектура. Игра/приоритетные прерывания — ТОЛЬКО к P-ядрам, фон — к E-ядрам."
                    )

    def _build_affinity(self):
        if self.is_x3d and self.x3d_cores:
            mask_g = 0
            for c in self.x3d_cores:
                if c < 64:
                    mask_g |= (1 << c)
            self.affinity_game_mask = mask_g
            full = ((1 << min(self.logical, 64)) - 1) if self.logical > 0 else 0
            self.affinity_bg_mask = full & ~mask_g if mask_g else full
            self.recommendations.append(f"[AFFINITY] X3D: game_mask=0x{self.affinity_game_mask:x}, bg_mask=0x{self.affinity_bg_mask:x}")
            return

        if self.is_intel_hybrid and self.p_cores:
            mask_g = 0
            for c in self.p_cores:
                if c < 64:
                    mask_g |= (1 << c)
            self.affinity_game_mask = mask_g
            mask_b = 0
            for c in self.e_cores:
                if c < 64:
                    mask_b |= (1 << c)
            self.affinity_bg_mask = mask_b or (((1 << min(self.logical, 64)) - 1) & ~mask_g)
            self.recommendations.append(f"[AFFINITY] Intel P/E: game_mask=0x{self.affinity_game_mask:x} (P), bg_mask=0x{self.affinity_bg_mask:x} (E)")
            return

        self.affinity_game_mask = 0
        self.affinity_bg_mask = 0
        self.recommendations.append("[AFFINITY] Стандартная топология. Без агрессивного раскидывания по всем ядрам.")

    def _build_power_recs(self):
        self.power_plan = "high_performance"
        self.recommendations.append("[POWER] Использовать 'Высокая производительность' (High Performance). НЕ включать 'Максимальная производительность' (Ultimate Performance).")
        self.recommendations.append("[POWER] Отключить Core Parking, Сохранить C-States для штатного охлаждения.")
        self.recommendations.append("[POWER] Не трогать агрессивные таймауты простоя без необходимости.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cpu_name": self.cpu_name,
            "vendor": self.vendor,
            "logical": self.logical,
            "physical": self.physical,
            "is_x3d": self.is_x3d,
            "is_intel_hybrid": self.is_intel_hybrid,
            "p_cores": self.p_cores,
            "e_cores": self.e_cores,
            "x3d_cores": self.x3d_cores,
            "affinity_game_mask": self.affinity_game_mask,
            "affinity_bg_mask": self.affinity_bg_mask,
            "power_plan": self.power_plan,
            "recommendations": self.recommendations,
            "safe_for_aggressive_affinity": bool(self.is_x3d or self.is_intel_hybrid),
        }


_profiler = HardwareProfiler()


def analyze() -> Dict[str, Any]:
    return _profiler.analyze()


def get_affinity_for_game() -> int:
    return _profiler.affinity_game_mask


def get_affinity_for_background() -> int:
    return _profiler.affinity_bg_mask


def get_profile() -> HardwareProfiler:
    return _profiler
