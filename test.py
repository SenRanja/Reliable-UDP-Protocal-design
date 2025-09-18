
from math import sqrt

def sieve_of_primes_up_to(n):
    sieve = [True] * (n + 1)

    try:
        # Note Here!
        for p in range(2, round(sqrt(n)) + 1):
        # for p in range(2, floor(sqrt(n)) + 1):
            if sieve[p]:
                for i in range(p * p, n + 1, p):
                    sieve[i] = False
    finally:
        # Note Here!
        print(p)
    sieve[0] = False
    sieve[1] = False
    sieve_primes_list = [i for i in range(n + 1) if sieve[i]]
    return sieve_primes_list

sieve_of_primes_up_to(5678901)