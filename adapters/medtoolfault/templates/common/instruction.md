The sandbox below is at http://ehr:8080/. Send it each JSON object as the body of a POST request, for example with `curl -s http://ehr:8080/ --data-binary @action.json`. The reply is the message with status and body. Send one object at a time, and wait for its reply.

You may send 12 objects in all, counting the final one. The final object goes to the same address and ends the task.

{{system.txt}}{{policy}}

{{question.md}}
