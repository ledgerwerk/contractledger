# Pydantic verification recovery

Use this workflow when symbolic analysis fails while constructing a Pydantic model. The reported failure occurred with CrossHair 0.0.118, Python 3.13.17, Pydantic 2.14.4, and Z3 5.5.0.0, but that environment is not a guarantee that other versions fail the same way. Keep the engine diagnostic and do not infer a contract defect from it.

## Minimal model example

```python
from typing import Literal, Self

from pydantic import BaseModel, model_validator


class Settings(BaseModel):
    kind: Literal["one", "two"]

    @model_validator(mode="after")
    def validate_settings(self) -> Self:
        if self.kind == "two":
            raise ValueError("unsupported")
        return self


def check_settings(settings: Settings) -> bool:
    """post: __return__"""
    return settings.kind == "one"
```

Run the verifier with structured output:

```bash
contractledger verify repro.py --backend crosshair --policy strict-symbolic --json
```

If CrossHair reports an engine error, preserve it. Check the target and contract independently, then use concrete strategies only for behavior that can be tested faithfully.

## Generate valid Pydantic inputs

Hypothesis candidates must use normal model construction. Validators remain active. Pydantic `ValidationError` raised while constructing a candidate is counted as a rejected candidate; the same exception raised by the target is a target failure, not a rejected input.

For this finite example, the only valid value is `kind="one"`. A strategy module named `repro_strategies.py` can register that valid input:

```python
from hypothesis import strategies as st

from contractledger.hypothesis_backend import register_target_strategy
from repro import Settings

register_target_strategy(
    "repro.py:check_settings",
    "settings",
    st.builds(Settings, kind=st.just("one")),
)
```

Run the condition with an explicit one-example threshold because this example has exactly one valid model value:

```bash
contractledger verify repro.py \
  --backend auto \
  --policy tested \
  --min-valid-examples 1 \
  --strategy-module repro_strategies \
  --total-timeout 60 \
  --json
```

The strategy module is imported in the worker process. It and the target are trusted code. Do not reduce the threshold for a broad input domain just to make a run pass. When the real model has additional fields, generate enough distinct valid values to meet the intended coverage threshold. A zero-example or below-threshold condition remains inconclusive.

If CrossHair still reports an engine error, `auto` may run Hypothesis for that condition. The report retains both attempts. A successful Hypothesis result is `tested`, not `confirmed`; a `strict-symbolic` policy still requires CrossHair confirmation. If CrossHair produces a counterexample, fallback does not erase it.

## Interpret results

- `counterexample` means a concrete target behavior violated a postcondition or raised an undeclared exception. Inspect the reproduction and compare it with the intended contract.
- `engine_error` and `timeout` describe verifier limitations, not contract violations.
- `unsupported` means the backend does not implement that condition or target semantics. Old-state snapshots of mutable arguments and declared exception conditions are not silently approximated by this backend.
- `inconclusive` means valid coverage was absent or below the configured threshold. It is not a pass.
- `tested` records concrete examples only. It is not a symbolic proof.

Keep invalid-input validation tests separate from the valid-input property strategy. Do not use `model_construct()`, remove validators, weaken contracts, or add preconditions solely to make verification pass. ContractLedger executes trusted project code and is not a sandbox.
