"""Figma tools. Tools of MCP servers are added while A1 runs (connectors/mcp/hub.py)."""

import re
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.connectors.figma.account import FigmaAccount, Link, read_link
from app.tools.base import Artifact, Prepared, Tool, ToolContext, ToolError, ToolOutput

MAX_TEXT = 4500


def _node_id(text: str) -> str:
    text = text.strip().replace("-", ":")
    if text and not re.fullmatch(r"I?\d+:\d+(;\d+:\d+)*", text):
        raise ValueError("this is not a frame_id from figma_read_file")
    return text


def _comment_id(text: str) -> str:
    if text and not re.fullmatch(r"\d{1,30}", text):
        raise ValueError("this is not a comment_id from figma_read_comments")
    return text


NodeId = Annotated[str, AfterValidator(_node_id)]
CommentId = Annotated[str, AfterValidator(_comment_id)]
FILE = Field(title="File", min_length=5, max_length=500, description="The Figma link, exactly as given.")
HIDDEN_FIELD = {"hidden": True}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReadFile(Input):
    file: str = FILE
    find: str = Field(
        default="", max_length=100,
        description="Only frames whose name or text has these words. Empty means an overview.",
    )


class ExportImage(Input):
    file: str = FILE
    frame_id: NodeId = Field(
        default="", max_length=100,
        description="From figma_read_file. Leave it out if the link points to a frame.",
    )


class ReadComments(Input):
    file: str = FILE


class PostComment(Input):
    file: str = Field(title="File", min_length=5, max_length=500, json_schema_extra=HIDDEN_FIELD,
                      description="The Figma link, exactly as given.")
    message: str = Field(title="Comment", min_length=1, max_length=3000)
    frame_id: NodeId = Field(
        default="", title="Frame", max_length=100, json_schema_extra=HIDDEN_FIELD,
        description="The frame to put the comment on, from figma_read_file.",
    )
    reply_to: CommentId = Field(
        default="", title="Reply to", json_schema_extra=HIDDEN_FIELD,
        description="Only for a reply: the comment_id that this answers.",
    )


def _figma(context: ToolContext) -> FigmaAccount:
    if context.services.figma is None:
        raise ToolError("Figma is not available.")
    return context.services.figma


def _address(link: Link, node: str = "") -> str:
    return f"https://www.figma.com/design/{link.key}" + (
        f"?node-id={node.replace(':', '-')}" if node else ""
    )


async def figma_read_file(value: ReadFile, context: ToolContext) -> ToolOutput:
    link = read_link(value.file)
    file, note = await _figma(context).file(link.key)
    wanted = value.find.lower().split()
    total = sum(len(page["frames"]) for page in file["pages"])
    lines = [f"{file['name']}: {len(file['pages'])} page(s), {total} frame(s). {note}".strip()]
    shown = 0
    for page in file["pages"]:
        lines.append(f"\nPage: {page['name']}")
        for frame in page["frames"]:
            texts = " | ".join(frame["texts"])
            if wanted and not all(w in f"{frame['name']} {texts}".lower() for w in wanted):
                continue
            if link.node and not wanted and frame["id"] != link.node and any(
                f["id"] == link.node for p in file["pages"] for f in p["frames"]
            ):
                continue
            # A narrow question gets the full text. An overview gets the start of each frame.
            length = 1500 if wanted or link.node else 160
            size = f", {frame['width']}x{frame['height']}" if frame["width"] else ""
            line = f"- {frame['name']} [frame_id {frame['id']}{size}]"
            line += f": {texts[:length]}" + ("…" if len(texts) > length else "") if texts else ""
            if sum(map(len, lines)) + len(line) > MAX_TEXT:
                lines.append("(There is more. Use `find` to look for something.)")
                break
            lines.append(line)
            shown += 1
        else:
            continue
        break
    if wanted and not shown:
        return ToolOutput(f"{lines[0]}\nNothing in this file matches '{value.find}'.")
    item = {"title": file["name"], "detail": f"Figma · {total} frames", "url": _address(link, link.node)}
    return ToolOutput("\n".join(lines), [Artifact("items", "Figma file", {"items": [item]})])


async def figma_export_image(value: ExportImage, context: ToolContext) -> ToolOutput:
    link = read_link(value.file)
    node = value.frame_id or link.node
    if not node:
        raise ToolError("Which frame? Use figma_read_file to find its frame_id.")
    figma = _figma(context)
    name = _frame_name(figma, link.key, node)
    image = await figma.image(link.key, node)
    return ToolOutput(
        f"The picture of {name} is on the screen. You cannot see it yourself, so do not describe it.",
        [Artifact("image", f"Figma: {name}", {"image": image, "alt": name, "url": _address(link, node)})],
    )


def _frame_name(figma: FigmaAccount, key: str, node: str) -> str:
    saved = figma.cached(key) or {"pages": []}
    for page in saved["pages"]:
        for frame in page["frames"]:
            if frame["id"] == node:
                return frame["name"]
    return f"frame {node}"


async def _comments(figma: FigmaAccount, key: str) -> list[dict]:
    return (await figma.json("GET", f"/files/{key}/comments")).get("comments", [])


def _writer(comment: dict) -> str:
    return comment.get("user", {}).get("handle", "someone")


async def figma_read_comments(value: ReadComments, context: ToolContext) -> str:
    comments = await _comments(_figma(context), read_link(value.file).key)
    roots = [c for c in comments if not c.get("parent_id")]
    roots.sort(key=lambda c: (bool(c.get("resolved_at")), _newest_first(c["created_at"])))
    if not roots:
        return "There are no comments on this file."
    done = sum(bool(c.get("resolved_at")) for c in roots)
    lines = [f"{len(roots) - done} open and {done} resolved comment(s), newest first."]
    for root in roots:
        state = ", resolved" if root.get("resolved_at") else ""
        lines.append(
            f"\n- {_writer(root)}, {_day(root['created_at'])}{state} "
            f"[comment_id {root['id']}]: {root.get('message', '')[:500]}"
        )
        replies = [c for c in comments if c.get("parent_id") == root["id"]]
        for reply in sorted(replies, key=lambda c: c["created_at"]):
            lines.append(f"  - {_writer(reply)} replied: {reply.get('message', '')[:300]}")
        if sum(map(len, lines)) > MAX_TEXT:
            lines.append("(Older comments are not shown.)")
            break
    return "\n".join(lines)


def _newest_first(text: str) -> float:
    return -datetime.fromisoformat(text).timestamp()


def _day(text: str) -> str:
    return f"{datetime.fromisoformat(text).astimezone():%d %b %Y}"


async def _root(figma: FigmaAccount, key: str, comment_id: str) -> dict:
    """Figma allows replies only to the first comment of a thread."""
    found = {c["id"]: c for c in await _comments(figma, key)}
    comment = found.get(comment_id)
    if comment is None:
        raise ToolError("That comment no longer exists. Read the comments again.")
    return found.get(comment.get("parent_id") or "", comment)


async def prepare_comment(value: PostComment, context: ToolContext) -> Prepared:
    figma = _figma(context)
    link = read_link(value.file)
    fields = [("Figma file", (await figma.meta(link.key)).get("name") or link.key),
              ("Posted as", figma.name or "")]
    if value.reply_to:
        root = await _root(figma, link.key, value.reply_to)
        fields.append(("Reply to", f"{_writer(root)}: {root.get('message', '')[:300]}"))
    elif value.frame_id:
        fields.append(("On", _frame_name(figma, link.key, value.frame_id)))
    return Prepared(fields)


async def figma_post_comment(value: PostComment, context: ToolContext) -> ToolOutput:
    figma = _figma(context)
    link = read_link(value.file)
    body: dict = {"message": value.message}
    if value.reply_to:
        body["comment_id"] = (await _root(figma, link.key, value.reply_to))["id"]
    elif value.frame_id:
        body["client_meta"] = {"node_id": value.frame_id, "node_offset": {"x": 0, "y": 0}}
    await figma.json("POST", f"/files/{link.key}/comments", body=body)
    item = {"title": "Open it in Figma", "detail": value.message, "url": _address(link, value.frame_id)}
    return ToolOutput(
        "The comment was posted in Figma.", [Artifact("items", "Figma comment", {"items": [item]})]
    )


TOOLS = [
    Tool(
        "figma_read_file", "Read a Figma file",
        "Lists pages and frames of a Figma file with their text and frame_id.",
        ReadFile, figma_read_file, untrusted_output=True,
    ),
    Tool(
        "figma_export_image", "Show a Figma frame",
        "Shows one frame as a picture on the screen. Figma allows this only a few times a month "
        "on free accounts, so use it only when the user wants to see a frame.",
        ExportImage, figma_export_image,
    ),
    Tool(
        "figma_read_comments", "Read Figma comments",
        "Lists the comments on a Figma file, open ones first.",
        ReadComments, figma_read_comments, untrusted_output=True,
    ),
    Tool(
        "figma_post_comment", "Post a Figma comment",
        "Posts a comment or a reply. The user sees it first and decides.",
        PostComment, figma_post_comment, prepare=prepare_comment,
    ),
]
