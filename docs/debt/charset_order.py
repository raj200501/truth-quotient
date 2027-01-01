"""Which of two guesses charset_normalizer 3.5.3 takes as the better one (CharsetMatch.__lt__), in thousandths, and a way without a circle.

  tq converge docs/debt/charset_order.py better better_by_steps

`mess` is its chaos, `fits` its coherence, and `wide` its multi_byte_usage.  In better_by_steps, `step` is mess // 5, which is made once for each guess.
The last lines of both are for two guesses that are otherwise alike, which the library leaves in the order that they come in."""


def better(mess: int, fits: int, wide: int, other_mess: int, other_fits: int, other_wide: int) -> bool:
    apart = mess - other_mess if mess > other_mess else other_mess - mess
    more = fits - other_fits if fits > other_fits else other_fits - fits
    if apart < 5 and more > 20:
        return fits > other_fits
    if apart < 5 and wide != other_wide:
        return wide > other_wide
    if mess != other_mess:
        return mess < other_mess
    return fits > other_fits


def better_by_steps(step: int, fits: int, wide: int, mess: int, other_step: int, other_fits: int, other_wide: int, other_mess: int) -> bool:
    if step != other_step:
        return step < other_step
    if fits != other_fits:
        return fits > other_fits
    if wide != other_wide:
        return wide > other_wide
    return mess < other_mess
