"""Marcas de lectura en milisegundos sobre PCM16 de 24 kHz. Solo memoria."""
import asyncio
import bisect
import difflib
import re
from array import array


def preview_model():
    """Modelo opcional de la caché local. Los parciales no encolan trabajo en el motor final."""
    from faster_whisper import WhisperModel
    return WhisperModel('base', device='cpu', compute_type='int8', cpu_threads=4,
                        local_files_only=True)


def preview_text(model, pcm):
    import numpy as np
    audio = np.frombuffer(pcm,dtype='<i2').astype(np.float32) / 32768
    segments, _ = model.transcribe(audio, language='es', beam_size=1, temperature=0.0,
                                   condition_on_previous_text=False, vad_filter=False)
    return ''.join(segment.text for segment in segments).strip()


def estimated(text, pcm):
    words = text.split()
    if not words:
        return []
    # Avanzar por tiempo de voz, sin repartir palabras por los silencios de puntuación.
    samples = array('h', pcm)
    voiced = [i // 24 for i in range(0, len(samples), 240)
              if max(map(abs, samples[i:i+240]), default=0) > 230]
    weights = [max(2, len(re.sub(r'\W', '', word))) + 1 for word in words]
    total = sum(weights)
    starts, pos = [], 0
    for weight in weights:
        starts.append(voiced[pos * len(voiced) // total] if voiced else pos * len(samples) // (24*total))
        pos += weight
    return starts


def align(model, text, pcm):
    import numpy as np
    # Whisper recibe la onda completa con silencios. Un VAD que los quite desajustaría el reloj.
    samples = np.frombuffer(pcm,dtype='<i2').astype(np.float32) / 32768
    audio = np.interp(np.arange(0,len(samples),1.5),np.arange(len(samples)),samples).astype(np.float32)
    segments, _ = model.transcribe(audio,language='es',word_timestamps=True,beam_size=1,
                                   vad_filter=False,condition_on_previous_text=False)
    heard = [word for segment in segments for word in (segment.words or [])]
    if not text:
        text = ''.join(word.word for word in heard).strip()[:4000]
    def clean(word): return re.sub(r'\W','',word.casefold())
    tokens = [clean(word) for word in text.split()]
    match = difflib.SequenceMatcher(None,tokens,[clean(w.word) for w in heard],autojunk=False)
    duration = len(pcm)//48
    anchors = {a+i: int(heard[b+i].start*1000) for a,b,n in match.get_matching_blocks()
               for i in range(n) if tokens[a+i] and 0 <= heard[b+i].start*1000 < duration}
    if not anchors:
        return text,estimated(text,pcm)
    anchors.setdefault(0,0)
    anchors[len(tokens)] = duration
    keys = sorted(anchors)
    starts=[]
    for i in range(len(tokens)):
        k = bisect.bisect_right(keys,i)
        a,b = keys[k-1:k+1]
        value = anchors[a]+(anchors[b]-anchors[a])*(i-a)//(b-a)
        starts.append(max(starts[-1] if starts else 0, value))
    return text,starts


async def marks(engine, text, pcm, *, local=False):
    native = getattr(pcm,'starts',[])
    if native and len(native)==len(text.split()) and native==sorted(native) and 0<=native[0]<=native[-1]<len(pcm)/48:
        return text,native
    model = getattr(engine,'model',None)
    if not local and model is not None and type(model).__module__.startswith('faster_whisper'):
        try:
            return await asyncio.wait_for(asyncio.to_thread(align,model,text,pcm),3.5)
        except Exception:
            pass  # El fallo de alineación no debe impedir la reproducción.
    return text,estimated(text,pcm)
