"""Presentation isolation for IR-SIM. Automated creation is headless by default.

IR-SIM currently constructs EnvPlot and input handlers even with display=False.
Replace only those presentation constructors during headless construction; leave
its world/object construction, seeding and all simulation methods untouched.
"""
from contextlib import ExitStack
from threading import RLock
from types import SimpleNamespace
from unittest.mock import patch

import irsim
import matplotlib
import numpy as np

_make = irsim.make
_lock = RLock()
_visual_backend = matplotlib.get_backend()


class _NoPlot:
    ax = None
    fig = None

    def __init__(self, *args, **kwargs):
        pass

    def _noop(self, *args, **kwargs):
        pass

    step = show = draw_trajectory = draw_points = draw_box = _noop
    draw_quiver = draw_quivers = clear_components = _init_plot = _noop


def _no_keyboard(env_ref=None, **kwargs):
    return SimpleNamespace(key_vel=np.zeros((3, 1)), key_id=kwargs.get('key_id', 0),
                           key_ang_max=kwargs.get('key_ang_max', 1.0),
                           key_lv_max=kwargs.get('key_lv_max', 3.0), listener=None)


def _no_mouse(*args, **kwargs):
    return SimpleNamespace(mouse_pos=None, left_click_pos=None, right_click_pos=None)


def make(world_name=None, projection=None, *, headless=None, **kwargs):
    """Default headless; headless=False or display=True explicitly enables visuals.

    This factory does not alter commands, dt, source/RNG state or world YAML.
    Scoped constructor substitution is serialized and restored before returning.
    Interactive input in keyboard-controlled worlds remains a manual concern.
    """
    if headless is None:
        headless = not kwargs.get('display', False)
    if not isinstance(headless, bool):
        raise TypeError('headless must be bool')
    with _lock:
        if not headless:
            # Headless IR-SIM switches to Agg. Restore the original display backend
            # for an explicitly requested subsequent manual session.
            matplotlib.use(_visual_backend)
            kwargs.setdefault('display', True)
            return _make(world_name, projection, **kwargs)
        if projection is not None:
            raise ValueError('Headless projection currently supports only canonical 2D worlds')
        if kwargs.get('save_ani') or kwargs.get('full'):
            raise ValueError('Animation/full-screen requires explicit manual visualization')
        kwargs.update(display=False, disable_all_plot=True)
        from irsim.env import env_base, env_config
        with ExitStack() as stack:
            stack.enter_context(patch.object(env_config, 'EnvPlot', _NoPlot))
            stack.enter_context(patch.object(env_base, 'KeyboardControl', _no_keyboard))
            stack.enter_context(patch.object(env_base, 'MouseControl', _no_mouse))
            return _make(world_name, projection, **kwargs)


def install_automated_default():
    """Route legacy tests through the same factory before their script executes."""
    irsim.make = make
