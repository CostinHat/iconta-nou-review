"""Cititorul final al fișei r7. E validează predicția k, C validează și ambele etaloane de clasă."""
import sys
from pathlib import Path
from citeste_pilot_poarta_17_5_F15 import check
from oracol_pilot_r7 import pair_r7


def main(args):
    phase, junit, scenes, rc, *rest = args
    if phase == "E" and not rest:
        check(phase, Path(junit), Path(scenes), int(rc))
    elif phase == "C" and len(rest) == 2:
        before, commit = rest
        check(phase, Path(junit), Path(scenes), int(rc), before, commit)
        pair_r7(Path(before), Path(scenes) / "pozitii", commit)
    else:
        raise ValueError("Argumente de fază")
    print("TRECE", phase)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, KeyError, TypeError, ValueError) as exc:
        sys.exit("REFUZ: " + str(exc))
