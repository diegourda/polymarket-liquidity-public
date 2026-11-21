"""Check the six illustrative orders in the venue's 19 November scoring guide."""

from fractions import Fraction


def replay():
    # Order fields as printed: example step, token, direction, quantity, distance in cents.
    orders = [
        (2, "m", "bid", 100, 1),
        (2, "m", "bid", 200, 2),
        (2, "complement", "ask", 100, 1),
        (3, "m", "bid", 100, Fraction(3, 2)),
        (3, "complement", "bid", 100, 2),
        (3, "complement", "ask", 200, Fraction(1, 2)),
    ]
    printed = [Fraction(0), Fraction(0)]
    by_equation = [Fraction(0), Fraction(0)]
    for step, token, direction, quantity, distance in orders:
        points = quantity * (1 - Fraction(distance, 3)) ** 2
        printed[step - 2] += points
        first_side = (token, direction) in {("m", "bid"), ("complement", "ask")}
        by_equation[0 if first_side else 1] += points

    def minimum_score(sides):
        # The worked example sets the midpoint to 0.50, inside the one-sided scoring band.
        return max(min(sides), max(sides) / 3)

    return [(*sides, minimum_score(sides)) for sides in (printed, by_equation)]


if __name__ == "__main__":
    for label, row in zip(("printed groups", "published equations"), replay(), strict=True):
        print(label, *(str(value) for value in row), sep=" | ")
