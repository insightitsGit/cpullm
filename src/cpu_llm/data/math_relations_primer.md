# Math relations primer

Written by Claude for CPU-LLM as an ingest source of standard, citable relations between mathematical terms.
Each sentence states one relation in a form the term-relation extractor reads. A sentence here is a stated
relation, not a checked one: the reframing node reports every row it uses with this chunk as its source.

## Numbers and parity

An even number is equivalent to a number divisible by 2.
An even number is equivalent to a number whose last binary digit is 0.
An odd number is equivalent to a number whose last binary digit is 1.
Halving an even number is equivalent to a binary right shift.
Halving is the inverse of doubling.
A prime number is a number with exactly two divisors.
An odd prime is a special case of an odd number.

## Collatz

The Collatz conjecture is equivalent to the statement that every positive integer lies in the backward tree of 1.
The backward tree of 1 is the set of numbers reached from 1 by the maps m to 2m and m to (m - 1)/3.
The Collatz conjecture is equivalent to the statement that no orbit diverges and the only cycle is the trivial cycle.
A divergent orbit implies an unbounded trajectory.
If an unbounded trajectory exists, then the Collatz conjecture is false.
If a nontrivial cycle exists, then the Collatz conjecture is false.
The Collatz map on 2-adic integers is conjugate to the binary shift map (Lagarias, 1985).
The binary shift map is a dynamical system with dense orbits.
The Collatz conjecture is a special case of a generalized Collatz problem.
A generalized Collatz problem is an undecidable problem (Conway, 1972).
A random walk with negative drift predicts that trajectories decrease on average.
A random walk with negative drift is a special case of a Markov chain.
The Terras density theorem implies that almost every positive integer has a finite stopping time.
The Collatz conjecture implies that every positive integer has a finite stopping time.
Every positive integer has a finite stopping time if and only if no positive integer has an infinite stopping time.
The Collatz conjecture is equivalent to the statement that the Syracuse map reaches 1 from every odd positive integer.
The Collatz conjecture implies that almost all Collatz orbits attain almost bounded values, which Tao proved in 2019.
A nontrivial cycle implies a cycle of length at least 17087915 (Eliahou, 1993).
A random walk model of stopping times predicts that the total stopping time of n grows like 2 log n / log(4/3).

## Goldbach

The Goldbach conjecture is equivalent to the statement that every even number greater than 2 is a sum of two primes.
The Goldbach conjecture is equivalent to the statement that every integer greater than 1 is the midpoint of two primes.
The midpoint of two primes is equivalent to a symmetric prime pair around n.
The Goldbach conjecture is equivalent to the statement that the sumset of the primes contains every even number greater than 2.
The sumset of the primes is a special case of an additive basis problem.
The Goldbach conjecture implies the weak Goldbach conjecture.
The weak Goldbach conjecture is a theorem proved by Helfgott in 2013.
The Hardy-Littlewood estimate predicts that the number of Goldbach representations grows like n divided by the square of log n.
A sieve method implies that every large even number is the sum of a prime and a number with at most two prime factors (Chen, 1973).
If an even number greater than 2 has no Goldbach representation, then the Goldbach conjecture is false.
The Goldbach conjecture is equivalent to the statement that every integer greater than 5 is a sum of three primes.
Ramaré's theorem implies that every even number is a sum of at most six primes (Ramaré, 1995).
The Montgomery-Vaughan theorem implies that almost every even number is a sum of two primes (Montgomery and Vaughan, 1975).
The Hardy-Littlewood estimate predicts that the smallest number of Goldbach representations near 2n grows like n divided by the square of log n.

## Erdős–Straus

The Erdős–Straus conjecture is equivalent to the statement that 4/n is a sum of three unit fractions for every n greater than 1.
The Erdős–Straus conjecture for primes implies the Erdős–Straus conjecture for every integer greater than 1.
A parametric family of unit fraction identities implies a solution for every prime it represents.
The Erdős–Straus conjecture is equivalent to the statement that 4/p is a sum of three unit fractions for every prime p.
The Erdős–Straus conjecture is equivalent to the statement that 4/p is a sum of three unit fractions for every prime p congruent to 1 modulo 24.
The Erdős–Straus conjecture is equivalent to the statement that 4/p is a sum of three unit fractions for every prime p that is a square modulo 840 (Mordell, 1969: the squares of units are 1, 121, 169, 289, 361 and 529).
If a prime p with no representation of 4/p as a sum of three unit fractions exists, then the Erdős–Straus conjecture is false.
The Erdős–Straus conjecture is a special case of the Erdős–Sierpiński problem on m/n as a sum of three unit fractions.
The Elsholtz-Tao estimate predicts that the average number of solutions of 4/p as a sum of three unit fractions grows like the cube of log p (Elsholtz and Tao, 2013).

## Riemann hypothesis

The Riemann hypothesis is equivalent to the statement that every nontrivial zero of the zeta function lies on the critical line.
The critical line is equivalent to the line of complex numbers with real part 1/2.
The Riemann hypothesis is equivalent to the statement that the sum of divisors of n is less than exp(gamma) n log log n for every n greater than 5040 (Robin, 1984).
The Riemann hypothesis is equivalent to the statement that the sum of divisors of n is at most H(n) + exp(H(n)) log H(n) for every positive integer n, where H(n) is the harmonic number (Lagarias, 2002).
The Riemann hypothesis is equivalent to the statement that |pi(x) - li(x)| is less than sqrt(x) log x / (8 pi) for every x at least 2657 (Schoenfeld, 1976).
The Riemann hypothesis is equivalent to the statement that the Mertens function grows no faster than x to the power 1/2 + epsilon for every epsilon greater than 0 (Littlewood, 1912).
The Riemann hypothesis is equivalent to the statement that every Keiper-Li coefficient is nonnegative (Li, 1997).
The Riemann hypothesis is equivalent to the Nyman-Beurling criterion on the density of a function space in L2(0, 1).
The Riemann hypothesis implies the Lindelöf hypothesis.
The Riemann hypothesis implies the prime number theorem.
The prime number theorem is equivalent to the statement that the zeta function has no zero on the line with real part 1.
The Riemann hypothesis is a special case of the generalized Riemann hypothesis.
The generalized Riemann hypothesis implies the weak Goldbach conjecture (Deshouillers, Effinger, te Riele and Zinoviev, 1997).
The Riemann hypothesis for curves over finite fields is a theorem proved by Weil in 1948.
The Hilbert-Pólya conjecture implies the Riemann hypothesis.
The Hilbert-Pólya conjecture is equivalent to the statement that the zeros of the zeta function are the eigenvalues of a self-adjoint operator.
If a nontrivial zero off the critical line exists, then the Riemann hypothesis is false.
If an n greater than 5040 with sum of divisors at least exp(gamma) n log log n exists, then the Riemann hypothesis is false.
Random matrix theory predicts that the spacings between zeros of the zeta function follow the GUE distribution (Montgomery, 1973; Odlyzko, 1987).
The prime number theorem predicts that the number of primes up to x grows like li(x).
