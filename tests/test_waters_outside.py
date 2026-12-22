import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("build_site", Path(__file__).parents[1] / "scripts" / "build_site.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)


def test_a_water_that_is_a_forecast_place_is_counted_once():
    directories = {"england": {"sites": [{"id": "ukk1", "name": "A beach"}]},
                   "scotland": {"sites": [{"id": "sepa-1", "name": "Loch"}, {"id": "sepa-2", "name": "Bay"}]},
                   "wales": None}
    assert bs.waters_outside(directories, [{"id": "sepa-1", "name": "Loch, north end"}]) == 2
