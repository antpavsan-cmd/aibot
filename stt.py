import os
CUDA_DLL_HANDLE = os.add_dll_directory(
	r"C:\Users\Anton\aibot\cuda-libs"
)

from faster_whisper import WhisperModel

model = WhisperModel("small", device="cuda", compute_type="float16")

def transcribe_audio(voicemes):
    segments, info = model.transcribe(voicemes, language="ru", beam_size=5, vad_filter=True, condition_on_previous_text=False)

    text = "".join(segment.text for segment in segments)

    return text
