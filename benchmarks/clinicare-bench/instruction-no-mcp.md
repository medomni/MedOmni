

## The same tools without MCP

If your tool list does not show the `mimic` tools, call them from the shell. `mimic` alone lists every tool and its parameters. `mimic <tool> key=value ...` runs one, for example `mimic list_admissions subject_id=123`. The command returns the same text as the MCP server. The same service also answers plain HTTP: `POST $MIMIC_TOOLS_URL/call-tool` with `{"tool": "...", "params": {...}}`.
