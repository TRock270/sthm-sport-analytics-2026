import sys
from pathlib import Path

# Make `import src...` work when pytest runs from the project root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import importlib.util

import pytest

BUILD_DIR = Path(__file__).resolve().parents[1] / "src" / "build"


def load_step(filename):
    """Import a numbered pipeline script (e.g. '02_load_and_type.py') as a module."""
    spec = importlib.util.spec_from_file_location(
        filename.removesuffix(".py"), BUILD_DIR / filename
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def raw_player_year_df():
    from src.build.raw_checks import load_raw_as_strings
    from src.utils.paths import RAW_XLSX

    if not RAW_XLSX.exists():
        pytest.skip("NFL_Combine_Since_2000.xlsx is not published in this repo; see README")

    return load_raw_as_strings()


@pytest.fixture(scope="session")
def typed_df(raw_player_year_df):
    return load_step("02_load_and_type.py").build_typed(raw_player_year_df)
