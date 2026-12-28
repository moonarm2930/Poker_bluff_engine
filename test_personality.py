import dataclasses
import pytest
from personality import Personality, PERSONALITIES

def make_p(**over):
    base = dict(name="X", tightness=0.05, aggression=0.5, bet_size=0.7, multiway_caution=0.02)
    base.update(over)
    return Personality(**base)

def test_bluffiness_defaults_to_zero():
    assert make_p().bluffiness == 0.0

@pytest.mark.parametrize("value", [0.0, 0.5, 1.0])
def test_bluffiness_accepts_the_whole_range(value):
    assert make_p(bluffiness=value).bluffiness == value

@pytest.mark.parametrize("value", [-0.01, 1.01, 2, -1])
def test_bluffiness_out_of_range_raises(value):
    with pytest.raises(ValueError, match="bluffiness"):
        make_p(bluffiness=value)

def test_every_preset_has_a_valid_bluffiness():
    assert all(0.0 <= p.bluffiness <= 1.0 for p in PERSONALITIES.values())

def test_bluffiness_ordering_of_the_presets():
    P = PERSONALITIES
    assert P["Wildcard"].bluffiness > P["Shark"].bluffiness > P["Dusty"].bluffiness
    assert P["Dusty"].bluffiness > max(P["Nitpick"].bluffiness, P["Callie"].bluffiness)

def test_bluffiness_can_be_copied_with_replace():
    changed = dataclasses.replace(PERSONALITIES["Nitpick"], bluffiness=0.9)
    assert changed.bluffiness == 0.9
    assert PERSONALITIES["Nitpick"].bluffiness == 0.05          # the original is untouched

def test_bluffiness_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        PERSONALITIES["Wildcard"].bluffiness = 0.0