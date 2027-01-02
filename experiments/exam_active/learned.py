from fractions import Fraction as Q


def join(a, b):
    return (a*b, a + b - a*b, a - a*b)


def pair(a, b, c, d):
    return (a*c - b*d, a*d + b*c)


def step(a, d, n):
    return (a - d + d*n, a*n - Q(1, 2)*d*n + Q(1, 2)*d*n*n)
