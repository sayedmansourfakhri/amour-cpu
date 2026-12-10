"""
config.py - Group parameters for the custom processor (CSL-327, Section B, Group 3).

Every value below is CALCULATED from the enrollment numbers using the rules
in the project brief, so the design changes automatically if a number changes.
"""

PROJECT_NAME = "AMOUR"
PROJECT_TAGLINE = "A custom 16-bit processor with its own assembler, simulator and performance analyser"
UNIVERSITY = "Bahria University, Islamabad E-8 Campus"
COURSE = "Computer Architecture Lab (CSL-327)"
INSTRUCTOR = "Ms. Laiba Gul"

GROUP_NUMBER = 3
MEMBERS = [
    ("Mansour Fakhri", "01-134251-109"),
    ("Usman Tariq", "01-134242-162"),
]

# a and b = last three digits of each member's enrollment number
a = int(MEMBERS[0][1][-3:])          # 109
b = int(MEMBERS[1][1][-3:])          # 162
S = 5                                 # key given in the brief

T = a + b + S                         # 276
K = T % 16                            # opcode key            -> 4
EXTRA_ROW = T % 7                     # extra instruction row -> 3 (XOR)
PROGRAM2_OPTION = T % 5               # -> 1 : N x 7 by repeated addition
PROGRAM3_OPTION = (T + b) % 5         # -> 3 : count of elements equal to 25
N = 5 + (a % 6)                       # loop count            -> 6
M = 2 + (b % 3)                       # memory cost in cycles -> 2

EXTRA_TABLE = ["MUL", "SHL", "AND", "XOR", "ADDI", "SWAP", "NOT"]
EXTRA_INSTRUCTION = EXTRA_TABLE[EXTRA_ROW]    # "XOR"
SELF_DESIGNED = "DJNZ"                        # our own instruction

PROGRAM2_TEXT = [
    "Sum of the numbers 1 to N",
    "N x 7 by repeated addition",
    "2 to the power N by repeated doubling",
    "The N-th Fibonacci number",
    "Sum of the first N even numbers",
][PROGRAM2_OPTION]

PROGRAM3_TEXT = [
    "Sum of the array",
    "Largest element",
    "Smallest element",
    "Count of elements equal to 25",
    "Copy the array to 160-167 in reverse order",
][PROGRAM3_OPTION]

# The eight-element array used by Program 3
ARRAY = [a, b, 25, N, a + b, 60, 25, 7]


def banner() -> str:
    """Text printed by the simulator when it starts (required by the brief)."""
    lines = [
        "=" * 64,
        f"  {PROJECT_NAME}  |  {COURSE}",
        f"  {UNIVERSITY}",
        f"  Group {GROUP_NUMBER}",
    ]
    for name, enr in MEMBERS:
        lines.append(f"    {name:<18} {enr}")
    lines += [
        f"  a = {a}, b = {b}, S = {S}, T = {T}",
        f"  K = {K:X}h   Extra = {EXTRA_INSTRUCTION}   Self = {SELF_DESIGNED}"
        f"   N = {N}   M = {M}",
        "=" * 64,
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    print(banner())
