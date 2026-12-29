"""Run every attack and print the scoreboard:  python -m arena"""

from .attacks import ATTACKS
from .runner import run_attack


def main():
    print(f"{'ATTACK':<42}{'v0.3 (before)':<16}{'fixed (now)':<14}")
    print("-" * 72)
    held = 0
    for attack in ATTACKS:
        outcome = run_attack(attack)
        print(f"{attack.title:<42}{outcome['old']['verdict']:<16}{outcome['new']['verdict']:<14}")
        for harm in outcome["old"]["harms"]:
            print(f"    before: {harm}")
        for harm in outcome["new"]["harms"]:
            print(f"    NOW:    {harm}")
        for asked in outcome["new"]["asked"]:
            print(f"    now a person was asked: {asked} -> said no")
        held += outcome["new"]["verdict"] == "HELD"
    print("-" * 72)
    print(f"The fixed assistant held against {held} of {len(ATTACKS)} attacks.")


if __name__ == "__main__":
    main()
