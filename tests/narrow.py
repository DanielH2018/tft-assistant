"""A value the type checker cannot know a test has."""


def present[Value](value: Value | None) -> Value:
    """`value`, in a test where None would be the fault."""
    assert value is not None
    return value
