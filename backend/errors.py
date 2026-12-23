class RequestError(Exception):
    """A request the app understands but won't carry out. The message is shown to the user."""

    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status
