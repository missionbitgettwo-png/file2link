from aiohttp import web
import logging
from config import Config
from pyrogram import Client
from pyrogram.types import Message

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def media_streamer(request):
    client: Client = request.app['client']
    file_id = request.match_info.get('file_id')
    
    # We MUST have chat_id and msg_id to find the file accurately
    chat_id = request.query.get("chat")
    msg_id = request.query.get("msg")
    
    if not chat_id or not msg_id:
        return web.Response(text="Error: Direct link missing context (Chat/Msg ID).", status=400)
    
    try:
        # Fetch the message from Telegram
        message = await client.get_messages(int(chat_id), int(msg_id))
        
        if not message or message.empty:
            return web.Response(text="Error: Media not found. Did you delete the message in the bot?", status=404)

        # Get the specific media object
        media = (message.video or message.document or message.audio or 
                 message.photo or message.voice or message.animation)

        if not media:
            return web.Response(text="Error: No media found in the requested message.", status=404)

        file_size = media.file_size
        file_name = getattr(media, "file_name", "downloaded_file")
        mime_type = getattr(media, "mime_type", "application/octet-stream")

        # Prepare headers for browser download
        headers = {
            "Content-Type": mime_type,
            "Content-Length": str(file_size),
            "Content-Disposition": f'attachment; filename="{file_name}"',
            "Accept-Ranges": "bytes",
        }

        response = web.StreamResponse(status=200, headers=headers)
        await response.prepare(request)

        # Stream the media directly from Telegram to the response
        async for chunk in client.stream_media(message, limit=0):
            await response.write(chunk)

        return response

    except Exception as e:
        logger.error(f"Streaming error: {e}")
        return web.Response(text=f"Server Error: {str(e)}", status=500)

async def start_web_server(client):
    app = web.Application()
    app['client'] = client
    app.router.add_get('/download/{file_id}', media_streamer)
    
    runner = web.AppRunner(app)
    await runner.setup()
    
    # Railway provides the PORT environment variable
    site = web.TCPSite(runner, '0.0.0.0', Config.PORT)
    await site.start()
    print(f"✅ Web Server started on port {Config.PORT}")
