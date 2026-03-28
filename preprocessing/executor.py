"""
PipelineExecutor

Runs a list of pipeline step definitions against a DataFrame
and returns the transformed DataFrame + a structured execution log.
"""

from datetime import datetime

import pandas as pd

from .steps import STEP_REGISTRY


class PipelineExecutor:

    def execute(self, df: pd.DataFrame, pipeline: list) -> tuple[pd.DataFrame, dict]:
        """
        Execute pipeline steps in step_order order.

        Returns
        -------
        (result_df, execution_log)

        execution_log keys
        ------------------
        applied_at       : ISO timestamp
        steps_executed   : list of per-step log dicts
        warnings         : aggregated warnings from all steps
        errors           : list of hard-error messages (step still continues)
        """
        steps_executed: list[dict] = []
        all_warnings:   list[str]  = []
        all_errors:     list[str]  = []

        # sort by step_order (missing order → placed last)
        sorted_steps = sorted(pipeline, key=lambda s: s.get('step_order', 9999))

        for step_def in sorted_steps:
            step_order = step_def.get('step_order', '?')
            step_name  = step_def.get('step_name', '')
            params     = step_def.get('params', {})

            step_fn = STEP_REGISTRY.get(step_name)
            if step_fn is None:
                msg = (f"Unknown step '{step_name}' at order {step_order}. "
                       "Check /preprocess/steps for valid names.")
                all_errors.append(msg)
                steps_executed.append({
                    'step_order': step_order,
                    'step_name':  step_name,
                    'status':     'error',
                    'note':       msg,
                })
                continue

            try:
                df, log_entry = step_fn(df, params)
                log_entry['step_order'] = step_order

                # bubble up per-step warnings into the global list
                step_warnings = log_entry.pop('warnings', [])
                if step_warnings:
                    all_warnings.extend(step_warnings)
                    log_entry['warnings'] = step_warnings   # keep on step too

                steps_executed.append(log_entry)

            except Exception as exc:
                msg = f"Step '{step_name}' (order {step_order}) raised: {exc}"
                all_errors.append(msg)
                steps_executed.append({
                    'step_order': step_order,
                    'step_name':  step_name,
                    'status':     'error',
                    'note':       msg,
                })
                # non-fatal — continue with next step

        log = {
            'applied_at':     datetime.utcnow().isoformat(),
            'steps_executed': steps_executed,
            'warnings':       all_warnings,
            'errors':         all_errors,
        }
        return df, log
