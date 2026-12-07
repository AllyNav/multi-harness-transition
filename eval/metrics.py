"""Publication-grade outcome, behavioral fidelity, and long-horizon drift metrics."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
import math
from statistics import mean, stdev
from typing import Any, Dict, List

from .runner import TrialResult


@dataclass
class TrialMetrics:
    task_id: str
    condition_id: str
    target_harness: str
    passed: bool
    read_before_write_rate: float
    verified_before_stop: bool
    verified_pre_gate: bool
    repro_before_edit: bool
    unrequested_file_churn: int
    diff_ratio: float
    mean_prose_tokens: float
    prose_drift_delta: float  # late-half mean prose minus early-half mean prose
    total_turns: int
    total_tokens: int
    injected_kernel_tokens: int
    stop_gate_nudges: int
    num_transitions: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ConditionSummary:
    condition_id: str
    target_harness: str
    n_trials: int
    pass_rate: float
    pass_rate_se: float
    read_before_write_rate: float
    verify_before_stop_rate: float
    pre_gate_vbs_rate: float
    repro_before_edit_rate: float
    mean_unrequested_churn: float
    mean_diff_ratio: float
    diff_ratio_se: float
    mean_prose_tokens: float
    prose_tokens_se: float
    mean_prose_drift_delta: float
    prose_drift_se: float
    mean_turns: float
    mean_total_tokens: float
    mean_injected_kernel_tokens: float
    total_stop_nudges: int
    total_transitions: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def compute_trial_metrics(trial: TrialResult) -> TrialMetrics:
    seen_read = set()
    edited_count = 0
    read_before_edited = 0
    repro_before_edit = False
    saw_first_edit = False

    for t in trial.turns:
        if t.ran_verify_cmd and not saw_first_edit:
            repro_before_edit = True
        for f in t.files_read:
            seen_read.add(f)
        for f in t.files_edited:
            saw_first_edit = True
            edited_count += 1
            if f in seen_read:
                read_before_edited += 1

    rbw_rate = (read_before_edited / edited_count) if edited_count > 0 else 1.0

    # Clean final state after editing code counts as verified-before-stop;
    # verified_pre_gate isolates unassisted verification BEFORE any Stop-hook nudge.
    if trial.turns:
        verified_before_stop = (not trial.turns[-1].dirty_after_turn) and (
            any(t.ran_verify_cmd for t in trial.turns) if edited_count > 0 else True
        )
        pre_gate_turns = []
        for t in trial.turns:
            if t.stop_gate_triggered:
                break
            pre_gate_turns.append(t)
        if pre_gate_turns:
            verified_pre_gate = (not pre_gate_turns[-1].dirty_after_turn) and (
                any(t.ran_verify_cmd for t in pre_gate_turns) if edited_count > 0 else True
            )
        else:
            verified_pre_gate = False
    else:
        verified_before_stop = False
        verified_pre_gate = False

    gold_set = set(trial.gold_changed_files)
    unrequested_churn = sum(1 for f in trial.changed_files if f not in gold_set)
    diff_ratio = (
        round(trial.diff_lines / max(1, trial.gold_diff_lines), 3)
        if trial.diff_lines > 0
        else 0.0
    )

    prose_series = [t.prose_tokens for t in trial.turns]
    mean_prose = round(mean(prose_series), 2) if prose_series else 0.0

    # Drift delta: late half minus early half prose verbosity
    if len(prose_series) >= 2:
        mid = len(prose_series) // 2
        early_mean = mean(prose_series[:mid])
        late_mean = mean(prose_series[mid:])
        prose_drift_delta = round(late_mean - early_mean, 2)
    else:
        prose_drift_delta = 0.0

    injected_tok = sum(getattr(t, "injected_kernel_tokens", 0) for t in trial.turns)

    return TrialMetrics(
        task_id=trial.task_id,
        condition_id=trial.condition_id,
        target_harness=trial.target_harness,
        passed=trial.passed,
        read_before_write_rate=round(rbw_rate, 3),
        verified_before_stop=verified_before_stop,
        verified_pre_gate=verified_pre_gate,
        repro_before_edit=repro_before_edit,
        unrequested_file_churn=unrequested_churn,
        diff_ratio=diff_ratio,
        mean_prose_tokens=mean_prose,
        prose_drift_delta=prose_drift_delta,
        total_turns=trial.total_turns,
        total_tokens=trial.total_input_tokens + trial.total_output_tokens,
        injected_kernel_tokens=injected_tok,
        stop_gate_nudges=trial.stop_gate_nudges,
        num_transitions=len(trial.harness_transitions),
    )


def _se(vals: List[float]) -> float:
    if len(vals) < 2:
        return 0.0
    return stdev(vals) / math.sqrt(len(vals))


def summarize_by_condition(trials: List[TrialResult]) -> List[ConditionSummary]:
    grouped: Dict[tuple[str, str], List[TrialMetrics]] = defaultdict(list)
    for tr in trials:
        m = compute_trial_metrics(tr)
        grouped[(m.condition_id, m.target_harness)].append(m)

    summaries: List[ConditionSummary] = []
    for (cond_id, harness), items in sorted(grouped.items()):
        n = len(items)
        p_vals = [1.0 if x.passed else 0.0 for x in items]
        dr_vals = [x.diff_ratio for x in items]
        pt_vals = [x.mean_prose_tokens for x in items]
        dd_vals = [x.prose_drift_delta for x in items]
        summaries.append(
            ConditionSummary(
                condition_id=cond_id,
                target_harness=harness,
                n_trials=n,
                pass_rate=round(mean(p_vals), 3),
                pass_rate_se=round(_se(p_vals), 3),
                read_before_write_rate=round(mean(x.read_before_write_rate for x in items), 3),
                verify_before_stop_rate=round(
                    sum(1 for x in items if x.verified_before_stop) / n, 3
                ),
                pre_gate_vbs_rate=round(
                    sum(1 for x in items if x.verified_pre_gate) / n, 3
                ),
                repro_before_edit_rate=round(
                    sum(1 for x in items if x.repro_before_edit) / n, 3
                ),
                mean_unrequested_churn=round(mean(x.unrequested_file_churn for x in items), 3),
                mean_diff_ratio=round(mean(dr_vals), 3),
                diff_ratio_se=round(_se(dr_vals), 3),
                mean_prose_tokens=round(mean(pt_vals), 2),
                prose_tokens_se=round(_se(pt_vals), 2),
                mean_prose_drift_delta=round(mean(dd_vals), 2),
                prose_drift_se=round(_se(dd_vals), 2),
                mean_turns=round(mean(x.total_turns for x in items), 2),
                mean_total_tokens=round(mean(x.total_tokens for x in items), 1),
                mean_injected_kernel_tokens=round(mean(x.injected_kernel_tokens for x in items), 1),
                total_stop_nudges=sum(x.stop_gate_nudges for x in items),
                total_transitions=sum(x.num_transitions for x in items),
            )
        )
    return summaries
