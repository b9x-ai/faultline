"""Render Faultline analysis as a Markdown comment for a pull request."""

_SEV = {"breaking": "🔴", "warning": "🟡", "info": "⚪"}


def render_comment(result: dict) -> str:
    impacts = result.get("impacts", [])
    if not impacts:
        return "### ⚡ Faultline\nNo model changes detected in this PR."

    breaking = result.get("breaking_count", 0)
    lines = ["### ⚡ Faultline — impact of this PR", ""]

    if breaking:
        lines.append(f"> 🔴 **{breaking} downstream model(s) will likely break.** Review before merging.")
    else:
        lines.append("> 🟡 Changes detected. No certain breaks found — review the warnings below.")
    lines.append("")

    for imp in impacts:
        head = f"#### `{imp['model']}` ({imp['kind']})"
        lines.append(head)
        if imp["removed_columns"]:
            lines.append(f"- removed: {', '.join('`'+c+'`' for c in imp['removed_columns'])}")
        if imp["added_columns"]:
            lines.append(f"- added: {', '.join('`'+c+'`' for c in imp['added_columns'])}")
        if not imp["downstream"]:
            lines.append("- ✅ nothing downstream depends on this. Safe.")
        else:
            lines.append("")
            lines.append("| downstream model | status | why |")
            lines.append("|---|---|---|")
            for d in imp["downstream"]:
                icon = _SEV.get(d["severity"], "⚪")
                lines.append(f"| `{d['model']}` | {icon} {d['severity']} | {d['reason']} |")
        lines.append("")

    lines.append("<sub>Static analysis by Faultline · B9X · your data never leaves CI</sub>")
    return "\n".join(lines)
