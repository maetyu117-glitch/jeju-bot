"""글을 먼저 띄우고, 다 만든 영상·사진을 그 글 자리에 붙임 (영상을 만드는 몇 초 동안 아무 답이 없던 것을 없앰)."""
import asyncio
import io
import logging

from telegram import InputMediaAnimation, InputMediaPhoto, InputMediaVideo
from telegram.error import RetryAfter, TimedOut

log = logging.getLogger("jejubot")


async def patient(send, tries=3):
    """보내기. 텔레그램이 '너무 빨라요'(RetryAfter) 하면 그만큼 기다렸다가 다시 보냄. send 는 부를 때마다 새로 보내는 함수."""
    for n in range(tries):
        try:
            return await send()
        except RetryAfter as e:
            if n == tries - 1:
                raise
            w = e.retry_after
            await asyncio.sleep(float(w.total_seconds() if hasattr(w, "total_seconds") else w) + .5)


class Fast:
    """msg 처럼 reply_animation · reply_video · reply_photo 를 부르면 먼저 띄운 글이 영상·사진으로 바뀜."""

    def __init__(self, msg, text, **kw):
        import games
        self.msg, self.text = msg, text
        self._first = asyncio.ensure_future(self._open(games.say, text, kw))

    async def _open(self, say, text, kw):
        try:
            return await say(self.msg, text, **kw)
        except Exception as e:
            log.warning("fast first failed: %r", e)
            return None

    async def _put(self, how, kind, media, filename=None, caption=None, parse_mode=None, reply_markup=None, width=None, height=None, **kw):
        raw = media if isinstance(media, (str, bytes)) else media.read()

        def body():
            return raw if isinstance(raw, str) else io.BytesIO(raw)
        size = {k: v for k, v in (("width", width), ("height", height)) if v}
        m = await self._first
        if m is not None and hasattr(m, "edit_media"):
            stream = {"supports_streaming": True} if kind is InputMediaVideo else {}
            for _ in range(3):
                try:
                    r = await m.edit_media(kind(body(), caption=caption, parse_mode=parse_mode, filename=filename, **size, **stream), reply_markup=reply_markup)
                    return r if hasattr(r, "message_id") else m
                except RetryAfter as e:
                    w = e.retry_after
                    await asyncio.sleep(float(w.total_seconds() if hasattr(w, "total_seconds") else w) + 1)
                except TimedOut:
                    raise
                except Exception as e:  # 먼저 띄운 글이 지워졌거나 하면 새로 보냄
                    log.warning("fast swap failed: %r", e)
                    break
        if reply_markup is not None:
            kw["reply_markup"] = reply_markup
        if filename:
            kw["filename"] = filename
        return await patient(lambda: getattr(self.msg, how)(body(), caption=caption, parse_mode=parse_mode, **size, **kw))

    async def reply_animation(self, media, **kw):
        return await self._put("reply_animation", InputMediaAnimation, media, **kw)

    async def reply_video(self, media, **kw):
        kw.pop("supports_streaming", None)
        return await self._put("reply_video", InputMediaVideo, media, **kw)

    async def reply_photo(self, media, **kw):
        return await self._put("reply_photo", InputMediaPhoto, media, **kw)

    async def fail(self, text, **kw):
        """영상을 못 붙였을 때: 먼저 띄운 글을 결과 글로 바꿈."""
        import games
        m = await self._first
        if m is not None:
            if text == self.text:
                return m
            try:
                await m.edit_text(games.prem_fn(text), parse_mode="HTML", **kw)
                return m
            except Exception as e:
                log.warning("fast fail edit: %r", e)
        return await games.say(self.msg, text, **kw)
