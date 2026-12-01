"""Journal identifiers share the Measurement Store's existing Kernel/Record IDs."""

import re

from aka.experiment.measurement_store import KERNEL_ID, RECORD_ID

IDEA_ID_RE = re.compile(r"idea_[0-9a-f]{32}")
EXPERIMENT_ID_RE = re.compile(r"experiment_[0-9a-f]{32}")
GATEWAY_RECORD_ID_RE = RECORD_ID
KERNEL_RECORD_ID_RE = KERNEL_ID
