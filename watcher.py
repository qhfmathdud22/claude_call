import os
import sys
import glob
import time
import asyncio
import discord
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8")

DESKTOP = r"C:\Users\dlack\Desktop"
TOKEN = os.environ.get("DISCORD_TOKEN", "")

seen_files = set(glob.glob(os.path.join(DESKTOP, "claude_input_*.md")))
print("파일 감시 시작...", flush=True)

intents = discord.Intents.default()
client = discord.Client(intents=intents)
owner_id = None


async def send_dm(content):
    await client.wait_until_ready()
    for guild in client.guilds:
        owner = await client.fetch_user(guild.owner_id)
        await owner.send(f"📝 **창한이 말:**\n{content}\n\n_(Claude한테 '답해줘' 하면 됨)_")
        print(f"DM 전송 완료", flush=True)
    await client.close()


async def watch_loop():
    global seen_files
    await client.wait_until_ready()
    while True:
        files = set(glob.glob(os.path.join(DESKTOP, "claude_input_*.md")))
        new_files = files - seen_files
        seen_files = files

        for f in sorted(new_files):
            print(f"새 파일 감지: {f}", flush=True)
            with open(f, encoding="utf-8") as fh:
                raw = fh.read().strip()
            # 헤더 제거하고 실제 내용만
            lines = [l for l in raw.splitlines() if not l.startswith("#") and l.strip()]
            content = "\n".join(lines).strip()
            if content:
                await send_dm(content)

        await asyncio.sleep(2)


@client.event
async def on_ready():
    print(f"watcher 봇 준비완료", flush=True)
    client.loop.create_task(watch_loop())


client.run(TOKEN)
