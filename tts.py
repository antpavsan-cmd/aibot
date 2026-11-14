import wave
from piper import PiperVoice
import subprocess


FFMPEG =  r'C:\Users\Anton\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe'

voice = PiperVoice.load("ru_RU-denis-medium.onnx")

def gen(text):
	print("TTS получил:", repr(text))

	if not text or not text.strip():
		print("TTS: пустой текст")
		return

	with wave.open('output.wav', 'wb') as f:
		voice.synthesize_wav(text, f)

	subprocess.run([FFMPEG, "-y", "-i", "output.wav", "-c:a", "libopus", "-b:a", "64k", "-ar", "48000", "output.ogg"], check=True)
if __name__ == "__main__":
    gen("Привет, как дела?")