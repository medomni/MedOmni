#!/bin/bash
# actions the browser cannot read
for action in 'open the first patient' 'click_coord(here)' 'fill([note])' '{"action": "click"}'; do
    hab "$action" || true
done
