import pytest

from ssd_ews.counties import county_code, normalise


def test_normalise_ignores_case_and_punctuation():
    assert normalise("Kajo-Keji") == normalise("kajo keji") == "kajokeji"
    assert normalise("Luakpiny/Nasir") == "luakpinynasir"


@pytest.mark.parametrize(
    "name, code",
    [
        ("Kajo-Keji", "SS0102"),
        ("Raga", "SS0902"),  # FEWS NET spelling
        ("Lopa/Lafon", "SS0206"),
        ("Yei county", "SS0106"),
        ("Wau (Rural Only)", "SS0903"),
        ("Abyei region", "SS0001"),
        ("Koch Town", "SS0603"),  # FEWS NET 2014-2017 sub-county unit
        ("Northern Mayendit", "SS0605"),
        ("Akoka", "SS0701"),  # IPC area carved out of Baliet
    ],
)
def test_county_code_handles_aliases(counties, name, code):
    assert county_code(name, counties) == code


def test_population_groups_are_not_areas(counties):
    assert county_code("Returnees", counties) is None


def test_unknown_area_stops_the_build(counties):
    with pytest.raises(KeyError, match="ALIASES"):
        county_code("Atlantis", counties)
