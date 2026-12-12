def transfer(source: int, destination: int, amount: int) -> tuple[int, int]:
    """
    Transfer money between accounts.

    pre: amount > 0
    pre: source >= amount
    pre: destination >= 0

    post[]: __return__[0] == source - amount
    post[]: __return__[1] == destination + amount
    post[]: sum(__return__) == source + destination

    Effects:
        pure
    """
    return source - amount, destination + amount
