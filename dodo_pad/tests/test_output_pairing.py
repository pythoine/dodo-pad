from dodo_pad.output_ports import pair_playback_ports


def test_stereo_and_mono_pairing():
    pairs = pair_playback_ports([
        "Built-in Audio Analog Stereo:playback_FL",
        "Built-in Audio Analog Stereo:playback_FR",
        "HDMI Output:playback_FL",
        "HDMI Output:playback_FR",
        "Mono Headset:playback_MONO",
    ])
    assert pairs[0] == (
        "Built-in Audio Analog Stereo",
        "Built-in Audio Analog Stereo:playback_FL",
        "Built-in Audio Analog Stereo:playback_FR",
    )
    assert pairs[1][1:] == ("HDMI Output:playback_FL", "HDMI Output:playback_FR")
    assert pairs[2][1] == pairs[2][2] == "Mono Headset:playback_MONO"
