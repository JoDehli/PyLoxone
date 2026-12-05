"""Collect accepted owning support contracts in ordinary pytest and CI.

Support modules remain fixture libraries; these explicit imports make their
selected lifecycle, authentication, warm-session and export cases visible.
"""
from test_port432 import (
    enable_custom_integrations,
    host,
    test_metadata_only_actual_host,
    test_live_token_save_revokes_before_persistence,
)
from test_flows432 import (
    test_ten_warm_registered_commands,
    test_public_skip_returns_queue_acceptance,
    test_pre_submit_host_skip_revoked,
    test_actual_unload_cleanup_independent,
    test_command_observer_failure_persist_and_group_still_run,
)
from test_support546 import (
    owner,
    test_status_no_capture_and_empty,
    test_off_retained_download_exact_archive,
    test_admin_denial,
    test_exact_entry_isolation_and_failure,
    test_unload_during_export_rejects_late_callback,
    test_snapshot_not_fresh_disk_metadata,
)
