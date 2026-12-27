# Errors in the app

How a screen tells the person that something went wrong.

- A list or wish that can't be read shows the screen's error state with «Try again».
- A failed save never shows an alert: the form stays open with the text, and the person can tap «Save» again.
- Deleting asks first, on the confirmation card with «Delete» and «Cancel».
- A failure the person sees is logged at `error` by the ViewModel that shows it.
