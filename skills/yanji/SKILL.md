---
name: yanji
description: Generate a private offline research tree from local Git and experiment notes.
---

# Yanji

Use this skill when the user wants a project map, a review of experiment paths, or a local HTML progress report.

1. Use the project directory they specified, or the current project if unambiguous. Use its Git root when available. Keep paths with spaces quoted.
2. Run the installed command once in the project's terminal.

       yanji "<project>" --json

   If the command is missing, explain that this skill needs the Yanji CLI. Offer the official installer below. Install only when requested.

       uv tool install https://github.com/Jacknegar/ResearchTree/releases/download/v0.1.0/yanji_tree-0.1.0-py3-none-any.whl

3. Return the local HTML path from the JSON and a brief count of research nodes, commits, working changes, and warnings. Explain a nonempty git_error. Match the user's language. If there are no recorded research relationships, say so. Never infer an experiment result from a commit title.

The command keeps the report on the machine running Hermes. Do not copy reports, private paths, or repository contents to other services. Do not set up hooks or write research nodes just to make a graph look complete.
