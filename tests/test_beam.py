def test_beam_x_function(beam):
    assert beam.beam_x == beam.elliptical_beam_x


def test_beam_shape_arbitrary(beam):
    "beam width at an arbitrary point should differ from the major axis size"
    assert beam.beam_x(beam.b - 0.001) != 2 * beam.a


def test_beam_shape_difference(beam):
    "beam width should differ at different y positions"
    assert beam.beam_x(0.01) != beam.beam_x(0.02)
