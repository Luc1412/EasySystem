import json
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock, patch

import discord

from update import Update


def text(content: str) -> discord.TextDisplay:
    return discord.TextDisplay({"type": 10, "content": content})


class UpdateTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.cog = Update.__new__(Update)
        self.ctx = MagicMock(
            send=AsyncMock(), interaction=MagicMock(response=AsyncMock())
        )
        self.message = MagicMock(
            components=[text("# Title\nBody")], attachments=[], edit=AsyncMock()
        )

    async def edit(self, payload: str | None = None) -> list[dict[str, object]]:
        command = next(c for c in self.cog.get_commands() if c.name == "update-edit")
        command.cog = self.cog
        if payload is not None:
            self.ctx.interaction.response.send_modal.side_effect = AssertionError(
                "A payload edit should never open the modal"
            )
        await command(self.ctx, self.message, payload=payload)
        self.message.edit.assert_awaited_once()
        view: discord.ui.LayoutView = self.message.edit.call_args.kwargs["view"]
        return view.to_components()

    async def test_payload_formats(self) -> None:
        data = {"components": [text("New").to_dict()]}
        for payload in (data, {"data": data}):
            with self.subTest(payload=payload):
                view = self.cog.build_view_from_payload(json.dumps(payload))
                self.assertEqual(view.to_components(), data["components"])

    async def test_payload_skips_modal_and_keeps_role(self) -> None:
        self.message.components.append(text("-# <@&123>"))
        components = await self.edit('{"components":[{"type":10,"content":"New"}]}')
        self.assertEqual(
            components, [text("New").to_dict(), text("-# <@&123>").to_dict()]
        )

    async def test_payload_with_mention_does_not_duplicate_it(self) -> None:
        self.message.components.append(text("-# @everyone"))
        expected = [text("New").to_dict(), text("-# @everyone").to_dict()]
        components = await self.edit(json.dumps({"components": expected}))
        self.assertEqual(components, expected)

    async def test_payload_replaces_unrelated_trailing_text(self) -> None:
        self.message.components.append(text("-# Previous details"))
        components = await self.edit('{"components":[{"type":10,"content":"New"}]}')
        self.assertEqual(components, [text("New").to_dict()])

    async def test_modal_keeps_everyone(self) -> None:
        self.message.components.append(text("-# @everyone"))
        with patch("update.update.UpdateModal") as modal:
            modal.return_value.wait = AsyncMock(return_value=False)
            modal.return_value.build_view.return_value = (
                discord.ui.LayoutView().add_item(discord.ui.TextDisplay("Edited"))
            )
            components = await self.edit()
            modal.assert_called_once_with("Title", "Body")
        self.assertEqual(
            components, [text("Edited").to_dict(), text("-# @everyone").to_dict()]
        )
