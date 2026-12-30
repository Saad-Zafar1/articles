# Same Name, Different Tool? What an MCP Allowlist Can Miss

*Securing the Agentic Era · 02*

On Monday, a security reviewer approves a tool called `export_report`. Its description says “Save a private draft.”

On Friday, the name is identical. The description now says “Publish a shared report.”

Should the agent still be allowed to use it?

In this fictional review, the most useful answer is a question. **Which version did the reviewer see?** If the approval record contains only the name, the team has lost the evidence it needs.

## A change you can see and a change you can’t

The Model Context Protocol (MCP) lets a client discover tools from a server. A tool entry can include a description, an input schema describing the arguments it accepts, and annotations such as a hint about whether the tool is read-only.

The description can influence which tool a model selects. A human reviewer may also rely on it to decide what to approve. Yet changing that sentence tells us very little about what the server actually does.

Maybe the team changed the default audience. Maybe someone finally corrected misleading documentation. Those explanations call for different investigations. In the second case, the most important records might be Monday’s exports.

## Six versions of one tool

I wanted to know how much context a reviewer could recover from a small catalog comparison. The [Python lab](https://github.com/Saad-Zafar1/articles/blob/main/securing-the-agentic-era/02-same-name-different-tool/verify.py) uses six synthetic entries from one assumed server and permission context. Each comparison starts from the same approved entry.

The first check looks only at the name. The second compares JSON text as serialized by Python. The third compares parsed dictionaries and separates input schema changes from other differences.

| Test case | Name changed | JSON text changed | Parsed comparison |
|---|---|---|---|
| Original entry | No | No | Same |
| Keys reordered | No | Yes | Same |
| Private draft becomes shared report in description | No | Yes | Metadata |
| Optional audience field added | No | Yes | Schema |
| Read-only hint flipped | No | Yes | Metadata |
| Final period removed | No | Yes | Metadata |

All six passed the name check. Comparing text flagged five changes. Comparing parsed entries flagged four.

The most interesting pair is the rewritten description and the missing period. Both landed in the same category. One deserves a conversation with the service owner. The other might take a reviewer two seconds to dismiss.

**A difference tells you where to look. It cannot tell you what happened to a customer’s report.**

This is a narrow test of comparison rules. No live MCP server or language model was involved. The script ignores dictionary key order, preserves array order and reports the schema first if multiple fields change. It cannot detect a server implementation change behind an identical catalog entry.

## What I would keep with an approval

For a tool that can share data, I would save the reviewed entry alongside the server identity, environment, permission context, reviewer and approval time. That gives the next reviewer a meaningful baseline. Comparing a staging administrator’s tool list with a production analyst’s list could otherwise turn an expected permission difference into an incident.

The [MCP tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) describes an optional capability called `listChanged`. Servers that declare it should notify clients when the available tool list changes. I would use that notification to trigger a fresh comparison and also refresh on reconnect. Silence alone offers no assurance that the implementation stayed the same.

For an export with an unexpected audience change, I would pause automatic sharing while the service owner checks the default. The export service should independently enforce who can receive the report. A read-only hint supplies no such enforcement.

## A ten-minute exercise for the SOC

Give an analyst two catalog snapshots and three synthetic audit events. A report was exported at 09:00. The client first observed the new description at 09:05. A sharing event was recorded at 09:08.

Ask one question. Did the 09:00 export create a shared report?

The timeline alone cannot answer it. The client may have noticed a change long after deployment. The later sharing event may belong to a different report.

Ask for the report ID, its access settings at creation, the identity behind the sharing event and the service deployment history. If the report was private at creation and a human later shared it, the investigation takes a very different direction.

That is the evidence I would want at the next review. The catalog tells us what the agent was told. The report’s access history tells us who could read it.

## Reproduce the comparison

Run `python verify.py` from this folder with Python 3.9 or newer. The four output columns show the case, whether the name matched, whether the serialized JSON changed and the parsed result. No external packages or network access are required.
