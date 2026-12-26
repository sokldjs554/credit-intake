"""Pass through the same two refiners without changing archived 86 code."""
from stage85.engine import compare as base
from stage86b.engine import refine as first
from stage86c.engine import refine as second


def compare(pdf,models,pool,head,notice=None,*,observe):
    result=base(pdf,models,pool,head,notice,observe=observe)
    return second(pdf,first(pdf,result,pool),pool)
