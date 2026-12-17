"""Thread-safe in-process workflow storage for the single-process demo."""

from threading import RLock

from app.models.schemas import WorkflowState

workflow_store: dict[str, WorkflowState] = {}
_workflow_lock = RLock()


def save_workflow(state: WorkflowState) -> None:
    """Store the latest workflow reference under a lock."""
    with _workflow_lock:
        workflow_store[state.workflow_id] = state


def get_workflow(workflow_id: str) -> WorkflowState | None:
    """Return a workflow when it exists in the current process."""
    with _workflow_lock:
        return workflow_store.get(workflow_id)
