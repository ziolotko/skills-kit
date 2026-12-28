"""What every check of a verify run shares: the step it fills in."""
SECONDS = 1800
SHOWN_LINES = 15
PASSED, FAILED, NOT_RUN, SKIPPED = "passed", "failed", "didn't run", "skipped"


class Step:
    def __init__(self, name: str, kind: "str | None" = None) -> None:
        self.name = name
        # The guide in `checks/` that says what to do when it doesn't pass.
        self.kind = kind
        self.status = SKIPPED
        self.seconds = 0.0
        self.log: "str | None" = None
        self.said: "list[str]" = []

    def as_json(self) -> dict:
        return {
            "name": self.name, "kind": self.kind, "status": self.status, "seconds": round(self.seconds, 1),
            "log": self.log, "said": self.said,
        }
