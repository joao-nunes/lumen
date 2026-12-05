"""Spec 012 §2.5, Q16 and Q17: the hosted model in use is the one whose placeholder replies were
measured. Changing the model, or the measurement prompt, fails here until it's measured again."""

import hashlib
import json
from pathlib import Path

from lumen.config import Settings
from lumen.privacy.hosted import MEASURED_MODELS

ROOT = Path(__file__).parents[2]
MEASURED = ROOT / "evals" / "rehydration" / "measured_model.json"
PROMPTS = ROOT / "src" / "lumen" / "privacy" / "prompts"


def test_the_default_model_and_the_gateways_list_are_the_ones_measured() -> None:
    record = json.loads(MEASURED.read_text())
    prompt = (PROMPTS / f"{record['prompt']}.txt").read_bytes()

    assert hashlib.sha256(prompt).hexdigest() == record["sha256"]
    assert {record["model"]} == MEASURED_MODELS
    assert Settings.model_fields["hosted_model"].default == record["model"]
