"""Choose the original System UI experiment or the follow-up Recents correction."""
import os
from pathlib import Path


def candidate_dir(build):
    versions = {"1": "patched", "2": "patched-r2"}
    return Path(build) / "android-systemui-after-rollback-r1" / versions[os.environ.get("ZUNO_SYSTEMUI_REVISION", "1")]
