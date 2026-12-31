A web browser runs beside you. You work in it with one command, one action at a time:

```bash
hab 'click_coord(420, 318)'
```

After each action, `hab` prints the step and the address of the page, and saves a new screenshot of 1280x720 pixels to `/workspace/screen.png`. Look at that picture before the next action. `hab` with no action takes the screenshot again and costs no step. The actions are listed below. Where the text below speaks of KEY_INFO, keep notes of your own.

The number of steps is limited, and `hab` shows how many are left. The browser's state when you stop is your answer, so write no answer file.

{{actions.md}}

{{hints.md}}

OBJECTIVE: {{goal}}
Treat the current benchmark date as Wednesday, February 25, 2026.
