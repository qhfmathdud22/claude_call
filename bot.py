import discord
import asyncio
import os
import whisper
import sounddevice as sd
import scipy.io.wavfile as wav
import numpy as np
import edge_tts
from datetime import datetime

TOKEN = os.environ.get("DISCORD_TOKEN", "")
FFMPEG_PATH = r"C:\ffmpeg\ffmpeg-master-latest-win64-gpl\bin\ffmpeg.exe"
MESSAGE_FILE = "pending_message.txt"
OUTPUT_DIR = r"C:\Users\dlack\Desktop"
SAMPLE_RATE = 16000
RECORD_SECONDS = 10

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

client = discord.Client(intents=intents)

owner_id = None
pending_message = None
waiting_for_user = False

print("Whisper 모델 로딩 중...", flush=True)
whisper_model = whisper.load_model("medium")
print("Whisper 로딩 완료!", flush=True)


def record_until_silence(filename, silence_duration=2.0, threshold=300, max_seconds=60):
    print("마이크 녹음 시작 (2초 침묵 시 자동 종료)...", flush=True)
    CHUNK = 1024
    silence_limit = int(SAMPLE_RATE / CHUNK * silence_duration)
    max_chunks = int(SAMPLE_RATE / CHUNK * max_seconds)
    chunks = []
    silent_chunks = 0
    started = False

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=CHUNK) as stream:
        while len(chunks) < max_chunks:
            data, _ = stream.read(CHUNK)
            rms = float(np.sqrt(np.mean(data.astype(np.float32) ** 2)))
            if rms > threshold:
                started = True
                silent_chunks = 0
                chunks.append(data.copy())
            elif started:
                chunks.append(data.copy())
                silent_chunks += 1
                if silent_chunks >= silence_limit:
                    break

    if chunks:
        audio = np.concatenate(chunks, axis=0)
        wav.write(filename, SAMPLE_RATE, audio)
    print("녹음 완료", flush=True)


async def play_tts(vc, text, filename):
    # ko-KR-InJoonNeural: 자연스러운 남성 목소리
    communicate = edge_tts.Communicate(text, voice="ko-KR-InJoonNeural")
    await communicate.save(filename)
    vc.play(discord.FFmpegPCMAudio(filename, executable=FFMPEG_PATH))


@client.event
async def on_ready():
    global owner_id
    print(f"봇 준비완료: {client.user}", flush=True)
    for guild in client.guilds:
        owner_id = guild.owner_id
        print(f"서버: {guild.name} | 오너 ID: {owner_id}", flush=True)
    client.loop.create_task(check_pending_message())


async def check_pending_message():
    global pending_message, waiting_for_user
    await client.wait_until_ready()
    while not client.is_closed():
        if os.path.exists(MESSAGE_FILE):
            with open(MESSAGE_FILE, "r", encoding="utf-8") as f:
                msg = f.read().strip()
            os.remove(MESSAGE_FILE)
            if msg:
                # 이미 음성채널에 있으면 먼저 나가기
                for vc in client.voice_clients:
                    await vc.disconnect(force=True)
                pending_message = msg
                waiting_for_user = True

                # 창한이가 이미 음성채널에 있으면 바로 입장
                for guild in client.guilds:
                    owner_member = guild.get_member(guild.owner_id)
                    if owner_member and owner_member.voice and owner_member.voice.channel:
                        print("이미 음성채널에 있음 - 바로 입장", flush=True)
                        waiting_for_user = False
                        pending_message = None
                        await handle_call(owner_member.voice.channel, msg)
                    else:
                        owner = await client.fetch_user(guild.owner_id)
                        await owner.send(f"Claude가 전화했습니다!\n음성채널 **일반**에 들어와주세요.")
                        print(f"DM 전송 완료 → {owner.name}", flush=True)
        await asyncio.sleep(2)


async def handle_call(channel, msg):
    vc = await channel.connect()
    loop = asyncio.get_event_loop()

    await play_tts(vc, msg, "tts_output.mp3")
    while vc.is_playing():
        await asyncio.sleep(0.3)
    await asyncio.sleep(0.5)

    await play_tts(vc, "말해봐. 다 말하면 2초 기다려.", "prompt.mp3")
    while vc.is_playing():
        await asyncio.sleep(0.3)

    wav_file = "recorded.wav"
    await loop.run_in_executor(None, record_until_silence, wav_file)

    print("음성 인식 중...", flush=True)
    result = await loop.run_in_executor(None, lambda: whisper_model.transcribe(wav_file, language="ko"))
    text = result["text"].strip()
    print(f"인식 결과: {text}", flush=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    md_path = os.path.join(OUTPUT_DIR, f"claude_input_{timestamp}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(f"# 음성 메시지 ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})\n\n")
        f.write(text)
    print(f"저장 완료: {md_path}", flush=True)

    await play_tts(vc, "잠깐만 기다려.", "done.mp3")
    while vc.is_playing():
        await asyncio.sleep(0.3)
    await asyncio.sleep(1)
    await vc.disconnect()


@client.event
async def on_voice_state_update(member, before, after):
    global pending_message, waiting_for_user

    if member.id != owner_id:
        return
    if after.channel is None or before.channel == after.channel:
        return
    if not waiting_for_user:
        return

    waiting_for_user = False
    msg = pending_message
    pending_message = None

    await asyncio.sleep(1)
    await handle_call(after.channel, msg)


client.run(TOKEN)
