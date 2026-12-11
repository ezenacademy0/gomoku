"""Map a historical CPU label to a real allowed core for synthetic actors ONLY."""
import os
from unittest.mock import patch


def synthetic_cpu3(case, stack):
    get_mask, set_mask = os.sched_getaffinity, os.sched_setaffinity
    original = get_mask(0)
    case.addCleanup(set_mask, 0, original)
    if 3 in original:
        return
    core = min(original)
    # The mocked API lives only for this temporary Python test and its fake children.
    stack.enter_context(patch.object(os, "sched_getaffinity",
        lambda pid: {3 if n == core else n for n in get_mask(pid)}))
    stack.enter_context(patch.object(os, "sched_setaffinity",
        lambda pid, mask: set_mask(pid, {core if n == 3 else n for n in mask})))
