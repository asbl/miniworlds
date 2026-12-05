"""Contract test for the public package namespace.

Editors and IDE plugins (miniworlds-editor, Thonny plugin) rely on
``miniworlds.__all__`` as the stable public surface: every public name must be
listed exactly once, and no public name may be missing.
"""
import types

import miniworlds


def test_all_matches_public_module_namespace():
    public = {
        name
        for name, value in vars(miniworlds).items()
        if not name.startswith("_") and not isinstance(value, types.ModuleType)
    }
    assert set(miniworlds.__all__) == public
    assert len(miniworlds.__all__) == len(set(miniworlds.__all__)), (
        "duplicate names in __all__"
    )
