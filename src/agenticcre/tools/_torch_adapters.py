"""Small torch modules used when adapting an external model for gReLU.

These live in their own module, and not inside the function that builds them,
because ``torch.save`` pickles a module by its import path. A class defined
inside a function has no import path, so a checkpoint of an adapted model could
not be written. Import this module lazily: it imports torch at import time, and
`agenticcre.tools.custom_models` must stay importable without torch.
"""

from __future__ import annotations

from torch import nn


class AddNewAxis(nn.Module):
    """Append a length axis of 1, turning ``(N, T)`` into ``(N, T, 1)``.

    gReLU's output convention is ``(N, n_tasks, output_len)``. A model that
    scores a whole element returns one value per task, so ``output_len`` is 1
    and the axis has to be added.
    """

    def forward(self, x):
        return x.unsqueeze(-1)
