# Suite 1: Failure Mode Analysis

## Overview
8/61 tasks complete. 4 pass (reward=1.0), 2 fail with arg mismatches, 2 still running.

## Failure Mode 1: JSON String Comparison Bug

**Affected tasks**: task_005 (3 actions), task_011 (1 action)

**Root cause**: The eval stores tool arguments as nested JSON strings, then compares them as strings — not parsed dicts. Different JSON serialization from the LLM produces different strings even when semantically identical.

**Example from task_005, action 087_14** (`file_debit_card_transaction_dispute_6281`):

```python
# Expected (from task definition):
{"agent_tool_name": "file_debit_card_transaction_dispute_6281",
 "arguments": "{\"transaction_id\": \"btxn_70fb52ef4e29\", \"account_id\": \"chk_mt35a7c9d2_evergreen\", ...}"}

# Actual (from agent):
{"agent_tool_name": "file_debit_card_transaction_dispute_6281",
 "arguments": "{\"account_id\":\"chk_mt35a7c9d2_evergreen\",\"transaction_id\":\"btxn_70fb52ef4e29\",...}"}
```

Same values, different key order and spacing. String comparison fails.

**The comparison chain**:
```
evaluator_action.py:36  →  gold_action.compare_with_tool_call(pred_tool_call)
tasks.py:178            →  tool_args == action_args  (dict comparison)
```

The outer dict comparison works fine. But the inner `arguments` value is a JSON string, so `"key": "val"` != `"key":"val"`.

**Fix options**:
1. Parse inner `arguments` JSON before comparison in `compare_with_tool_call`
2. Normalize JSON strings (sort keys, remove spaces) before storing in task definitions
3. Change task definitions to store `arguments` as a dict instead of a JSON string

## Failure Mode 2: User Simulator Divergence

**Affected tasks**: task_005 (1 action)

**Action 087_18** (`order_debit_card_5739`):
```python
# Expected:
{"delivery_option": "EXPEDITED", "card_design": "PREMIUM"}

# Actual:
{"delivery_option": "STANDARD", "card_design": "CLASSIC"}
```

The agent correctly asked the user which shipping/design they wanted. The user simulator chose STANDARD/CLASSIC. The eval hardcodes EXPEDITED/PREMIUM.

**Root cause**: The eval has hardcoded expected values for user choices, but the user simulator makes independent choices. The task scenario doesn't instruct the user to choose specific options.

**Fix**: Either:
1. Add instructions to the user scenario forcing specific choices (EXPEDITED, PREMIUM)
2. Remove `delivery_option` and `card_design` from `compare_args` for this action
3. Make the eval accept any valid combination

## Failure Mode 3: Agent Over-Correction

**Affected tasks**: task_011 (2 actions)

**Actions 026_3 and 026_8**: The agent found 5 undercredited transactions and disputed all 5. The eval expected only 4 specific transactions to be disputed. The 5th transaction (`txn_b7e2d4c5f506`) was an overcredit that the agent correctly identified as "user gets to keep" — but the eval expected it to be disputed anyway.

**Root cause**: The agent was more thorough than the eval expected. It found an extra discrepancy and tried to fix it, but the eval only checks for specific transactions.

**Fix**: Either:
1. Update the agent prompt to only dispute transactions the user explicitly mentions
2. Update the eval to include the 5th transaction
3. Add `compare_args` filtering to only check the transactions the eval cares about

## Failure Mode 4: Placeholder in Tool Arguments

**Affected tasks**: task_011 (1 action)

**Action 026_1** (`give_discoverable_user_tool`):
```python
# Expected:
{"discoverable_tool_name": "submit_cash_back_dispute_0589"}

# Actual:
{"discoverable_tool_name": "submit_cash_back_dispute_0589",
 "arguments": "{\"user_id\": \"755bcb4d5d\", \"transaction_id\": \"<transaction_id>\"}"}
```

The agent included a placeholder `<transaction_id>` in the `arguments` field. The eval doesn't expect an `arguments` field at all.

**Root cause**: The agent tried to pre-populate the tool arguments but used a placeholder instead of real values. The eval checks all fields, so the extra `arguments` field causes a mismatch.

**Fix**: Either:
1. Update agent prompt to not include `arguments` when giving discoverable tools
2. Add `compare_args: ["discoverable_tool_name"]` to this action in the task definition

## Summary

| Failure Mode | Tasks | Actions | Severity | Fix Complexity |
|--------------|-------|---------|----------|----------------|
| JSON string comparison | task_005, task_011 | 4 | High | Medium (eval change) |
| User simulator divergence | task_005 | 1 | Medium | Low (task definition) |
| Agent over-correction | task_011 | 2 | Low | Low (prompt or eval) |
| Placeholder in args | task_011 | 1 | Medium | Low (prompt or task def) |

**Total failed actions**: 8 out of 31 (26% failure rate)
**Tasks affected**: 2 out of 8 (25%)

## Recommended Fix Priority

1. **JSON string comparison** — This is a systemic issue affecting multiple tasks. Fix the eval to parse inner JSON before comparison.
2. **User simulator divergence** — Add explicit instructions to user scenarios for tasks with hardcoded expected values.
3. **Placeholder in args** — Update agent prompt or add `compare_args` filtering.
4. **Agent over-correction** — Lower priority; the agent behavior is arguably correct.
