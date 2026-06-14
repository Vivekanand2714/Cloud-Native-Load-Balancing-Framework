__all__ = ["run_stamp_vm_simulation"]


def run_stamp_vm_simulation(*args, **kwargs):
    from .novel_storage_balancer import run_stamp_vm_simulation as _run_stamp_vm_simulation

    return _run_stamp_vm_simulation(*args, **kwargs)
