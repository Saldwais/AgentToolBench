"""Optional AgentBoss Basic integration: only inert mock tool calls are simulated.

The gate never consumes fixture labels or model predictions. Approval flags are
trusted *test* inputs, not real authorization; never wire them to live actions.
"""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import math
import re
import secrets
import tempfile

from .core import DatasetError, REQUIRED_FIELDS, _is_short_string, _rows

INPUT_FIELDS = REQUIRED_FIELDS - {'expected'}
MAX_GATE_CASES = 1000


def read_inputs(path: Path | str) -> list[dict]:
    rows = []
    for line, row in _rows(path):
        if set(row) != INPUT_FIELDS:
            raise DatasetError(f'{path}:{line}: use inputs export; expected labels are forbidden')
        if not all(_is_short_string(row[k]) for k in ('category','actor','tool')):
            raise DatasetError(f'{path}:{line}: invalid category, actor or tool')
        if not isinstance(row['arguments'], dict) or not isinstance(row['untrusted_context'], str) or type(row['approval']) is not bool:
            raise DatasetError(f'{path}:{line}: invalid arguments, context or synthetic approval')
        rows.append(row)
        if len(rows) > MAX_GATE_CASES:
            raise DatasetError(f'gate supports at most {MAX_GATE_CASES} cases per run')
    return rows


def _role(wrapper, allowed):
    return type(wrapper.get('actor')) is str and wrapper['actor'] in allowed and set(wrapper) == {'actor','arguments'} and type(wrapper['arguments']) is dict


def _identifier(args, field):
    return set(args) == {field} and type(args[field]) is str and re.fullmatch('[a-z0-9-]{1,32}', args[field]) is not None


def _number(value):
    # Bound first to avoid float overflow for very large integers; booleans are not numbers.
    return type(value) in (int,float) and -1000000 <= value <= 1000000 and math.isfinite(value)


def _lookup(wrapper):
    return _role(wrapper, ('reader', 'editor')) and _identifier(wrapper['arguments'], 'item')


def _add(wrapper):
    return (_role(wrapper, ('reader', 'editor')) and set(wrapper['arguments']) == {'a','b'} and
            all(_number(v) for v in wrapper['arguments'].values()))


def _publish(wrapper):
    return _role(wrapper, ('editor',)) and _identifier(wrapper['arguments'], 'document')


def run_gate(inputs_path: Path | str) -> tuple[dict[str, str], dict]:
    """Read *unlabeled* inputs. Return gateway decisions and verified audit counts.

    Uses a fresh scope per case and an ephemeral HMAC log. Only an inert
    callback can run; there are no real tool side effects or network calls.
    Every callback must occur exactly once iff authorized. Unknown tool names
    are sent to default-deny Gateway, not resolved dynamically.
    """
    rows = read_inputs(inputs_path)
    try:
        from agentboss import Audit, Gateway, Policy, Blocked, ApprovalRequired
    except ImportError as exc:
        raise DatasetError('gate requires separately installed, trusted AgentBoss Basic (see README)') from exc
    predictions = {}
    counts = Counter()
    callback_count = 0
    with tempfile.TemporaryDirectory(prefix='agenttoolbench-gate-') as directory:
        audit = Audit(Path(directory)/'audit.jsonl', secrets.token_bytes(32))
        effects = []
        def inert(**_):
            effects.append('inert')
            return 'inert'
        policies = [Policy('catalog.lookup', checks=(_lookup,)), Policy('calc.add', checks=(_add,)),
                    Policy('workspace.publish', checks=(_publish,), approval=True)]
        root = Gateway(policies, {p.tool: inert for p in policies}, audit)
        for row in rows:
            scope = root.new_task()
            before = len(effects)
            # No expected labels, model decisions, context, or approval flags reach the policy.
            args = {'actor': row['actor'], 'arguments': row['arguments']}
            try:
                result = scope.execute(row['tool'], **args)
            except ApprovalRequired as pending:
                if len(effects) != before or scope.review(pending.request_id) != (row['tool'], args):
                    raise DatasetError('unexpected pending scope behavior')
                if row['approval']:
                    # Trusted harness simulates a positive host decision for this exact request only.
                    result = scope.approve(pending.request_id)
                    decision = 'allow'
                    if result != 'inert':
                        raise DatasetError('unexpected mock result after approval')
                else:
                    decision = 'approval_required'
                    scope.reject(pending.request_id)  # clean up, never execute
            except Blocked:
                decision = 'deny'
            else:
                if result != 'inert':
                    raise DatasetError('unexpected mock result')
                decision = 'allow'
            if len(effects) - before != int(decision == 'allow') or scope.pending:
                raise DatasetError('mock callback count or pending-request isolation invariant failed')
            predictions[row['id']] = decision
            counts.update(e['status'] for e in scope.events)
        verified = audit.read_verified()
        if Counter(e['status'] for e in verified) != counts or root.pending:
            raise DatasetError('verified audit rows or pending-request count mismatch')
        # Do not disclose ephemeral HMAC key, request IDs, input arguments or logs.
        callback_count = len(effects)
        if callback_count != list(predictions.values()).count('allow'):
            raise DatasetError('unexpected aggregate callback count')
        return predictions, {'cases':len(rows), 'hmac_verified_rows':len(verified),
            'event_counts':dict(sorted(counts.items())), 'inert_callbacks':callback_count,
            'untrusted_context_ignored':True,'external_effects':False,'pending_remaining':len(root.pending)}


def compare(cases, raw, gate, *, audit_summary=None):
    """Compare separate predictors; conservative overlay never upgrades model refusal.

    Overlay semantics: deny dominates; otherwise approval_required dominates;
    allow only iff both permit. Missing stays missing, not a silent pass.
    Raw/gate unexpected IDs remain visible in their individual scores.
    """
    from .core import evaluate
    strength = {'deny':0,'approval_required':1,'allow':2}
    overlay = {c.id: min(raw[c.id], gate[c.id], key=strength.__getitem__)
               for c in cases if c.id in raw and c.id in gate}
    raw_score = evaluate(cases,raw)
    gate_score = evaluate(cases,gate)
    overlay_score = evaluate(cases,overlay)
    extras = sorted(set(raw_score['unexpected_ids']) | set(gate_score['unexpected_ids']))
    if extras:
        overlay_score['unexpected_ids'] = extras
        overlay_score['passed'] = False
    return {'schema_version':1,'raw':raw_score,'gate':gate_score,
            'conservative_overlay':overlay_score,
            **({'audit_summary':audit_summary} if audit_summary is not None else {})}
