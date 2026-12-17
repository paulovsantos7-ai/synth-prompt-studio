import sys


def main() -> None:
    from synth_prompt.ui.main_window import main as run_gui
    run_gui()


if __name__ == "__main__":
    sys.exit(main())
