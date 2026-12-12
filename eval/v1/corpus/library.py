"""Calculations for library."""


def late_fee(n):
    return max(0, n - 2) * 3
