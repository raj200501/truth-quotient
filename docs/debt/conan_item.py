"""How Conan 2.36.0 compares one item of a version, such as the 10 and the 1k of 1.1.10 and 1.1.1k (_VersionItem.__lt__ in conan/internal/model/version.py), with what str() gives as a part of its own, and a way to compare them that is an order.

  tq converge docs/debt/conan_item.py before before_fixed"""


def before(is_text: bool, number: int, text: str, other_is_text: bool, other_number: int, other_text: str) -> bool:
    if not is_text and not other_is_text and number != other_number:
        return number < other_number
    if text != other_text:
        return text < other_text
    if number != other_number:        # from here on for completeness: in Conan, two with the same text are the same
        return number < other_number
    return other_is_text and not is_text


def before_fixed(is_text: bool, number: int, text: str, other_is_text: bool, other_number: int, other_text: str) -> bool:
    if other_is_text and not is_text:      # a number comes before a text
        return True
    if is_text and not other_is_text:
        return False
    if number != other_number and not is_text:
        return number < other_number
    if text != other_text:
        return text < other_text
    return number < other_number
