"""Train an opt-in local classifier from provided PCM WAVs, without recording a microphone."""
import argparse, json, hashlib, math, wave
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
ROOT=Path(__file__).resolve().parents[2]
MODELS=ROOT/'models/wakeword'

def read_wav(path, positive=False, return_info=False):
    """Read without modifying the source; locate one word using 20 ms RMS frames.

    A single loud sample is not speech. Short transient groups are ignored, but
    multiple sustained groups or a long utterance are rejected, never cropped
    to an arbitrary strongest two-second window.
    """
    name = Path(path).name
    with wave.open(str(path), 'rb') as w:
        if w.getsampwidth() != 2:
            raise ValueError(f'Muestra {name}: se necesita WAV PCM de 16 bits.')
        channels = w.getnchannels()
        rate = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, channels).mean(axis=1)
    if not len(x):
        raise ValueError(f'Muestra {name}: la grabación está vacía. Vuelve a grabarla.')
    if rate != 16000:
        divisor = math.gcd(rate, 16000)
        x = resample_poly(x, 16000 // divisor, rate // divisor)
    info = {'source_duration_seconds': len(x) / 16000, 'trim_start_seconds': 0.,
            'trim_end_seconds': len(x) / 16000, 'method': 'unchanged_negative'}
    if positive:
        frame = 320  # 20 ms at 16 kHz
        frames = np.pad(x, (0, (-len(x)) % frame)).reshape(-1, frame)
        rms = np.sqrt(np.mean(frames * frames, axis=1))
        threshold = max(80., float(np.percentile(rms, 20)) * 4., float(rms.max()) * .08)
        active = np.flatnonzero(rms >= threshold)
        # Bridge pauses of up to 200 ms within a word. Require at least 80 ms
        # of actual activity so isolated taps/clicks do not extend its bounds.
        groups = np.split(active, np.flatnonzero(np.diff(active) > 11) + 1)
        speech = [g for g in groups if len(g) >= 4]
        if not speech:
            raise ValueError(f'Muestra {name}: no se detecta una palabra clara sobre el ruido. '
                             'Vuelve a grabar una sola vez «Bobik», cerca del micrófono y en silencio.')
        if len(speech) > 1:
            raise ValueError(f'Muestra {name}: se detectan {len(speech)} segmentos de voz separados. '
                             'Vuelve a grabar diciendo «Bobik» una sola vez, sin otras voces ni ruidos.')
        start = max(0, int(speech[0][0]) * frame - 1600)
        end = min(len(x), (int(speech[0][-1]) + 1) * frame + 1600)
        if end - start > 32000:
            raise ValueError(f'Muestra {name}: la voz ocupa {(end-start)/16000:.2f} s; '
                             'el máximo es 2 s. Vuelve a grabar solo «Bobik», sin frases adicionales.')
        info.update(method='frame_rms_v1', trim_start_seconds=start / 16000,
                    trim_end_seconds=end / 16000, activity_threshold_rms=threshold,
                    ignored_transient_groups=sum(0 < len(g) < 4 for g in groups))
        word = x[start:end]
        x = np.zeros(48000)
        x[6400:6400 + len(word)] = word
    clip = np.clip(x, -32768, 32767).astype(np.int16)
    return (clip, info) if return_info else clip

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('dataset',type=Path); p.add_argument('--output',type=Path,default=MODELS/'bobik_user_experimental.onnx'); args=p.parse_args()
    folders={k:sorted((args.dataset/k).glob('*.wav')) for k in ['train/positive','train/negative','test/positive','test/negative']}
    if any(len(v)<2 for v in folders.values()): p.error('Need at least two WAV files in each train/positive, train/negative, test/positive, test/negative folder; substantially more data is recommended.')
    train_hashes={hashlib.sha256(f.read_bytes()).hexdigest() for k,v in folders.items() if k.startswith('train') for f in v}
    test_hashes={hashlib.sha256(f.read_bytes()).hexdigest() for k,v in folders.items() if k.startswith('test') for f in v}
    if train_hashes & test_hashes: p.error('Identical train/test audio detected. Use independent recordings.')
    if args.output.exists(): p.error('Output already exists; choose a new --output to preserve previous models.')
    prepared = {}
    try:
        for key, files in folders.items():
            for file in files:
                prepared[file] = read_wav(file, key.endswith('positive'), return_info=True)
    except (wave.Error, EOFError) as exc:
        raise ValueError(f'Muestra {file.name}: WAV no válido. Vuelve a grabarla.') from exc
    # Load training dependencies only after every recording has passed validation.
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    import onnx
    from onnx import helper, numpy_helper, TensorProto
    from openwakeword.utils import AudioFeatures
    from openwakeword.model import Model
    np.random.seed(24031)
    features=AudioFeatures(melspec_model_path=str(MODELS/'melspectrogram.onnx'),embedding_model_path=str(MODELS/'embedding_model.onnx'),inference_framework='onnx',ncpu=2)
    xx=[]; yy=[]
    for key in ['train/positive','train/negative']:
        label=int(key.endswith('positive'))
        for file in folders[key]:
            clip=prepared[file][0]; features.reset()
            for j,offset in enumerate(range(0,len(clip)-1279,1280)):
                features(clip[offset:offset+1280])
                if j<5 or (label and not 16<=j<=25): continue
                xx.append(features.feature_buffer[-16:].copy().reshape(-1)); yy.append(label)
    X=np.stack(xx); scale=StandardScaler().fit(X)
    clf=LogisticRegression(C=.03,class_weight='balanced',random_state=24031,max_iter=1500).fit(scale.transform(X),yy)
    weights=(clf.coef_[0]/scale.scale_).astype(np.float32).reshape(1536,1)
    bias=np.array([clf.intercept_[0]-sum(clf.coef_[0]*scale.mean_/scale.scale_)],dtype=np.float32)
    graph=helper.make_graph([helper.make_node('Flatten',['input'],['flat'],axis=1),helper.make_node('MatMul',['flat','w'],['linear']),helper.make_node('Add',['linear','b'],['logits']),helper.make_node('Sigmoid',['logits'],['output'])],'bobik_user_experimental',[helper.make_tensor_value_info('input',TensorProto.FLOAT,[None,16,96])],[helper.make_tensor_value_info('output',TensorProto.FLOAT,[None,1])],[numpy_helper.from_array(weights,'w'),numpy_helper.from_array(bias,'b')])
    model=helper.make_model(graph,opset_imports=[helper.make_opsetid('',13)]); model.ir_version=8; onnx.checker.check_model(model)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    if args.output.exists(): p.error('Output already exists; choose a new --output to preserve previous models.')
    onnx.save(model,args.output)
    detector=Model(wakeword_models=[str(args.output)],inference_framework='onnx',melspec_model_path=str(MODELS/'melspectrogram.onnx'),embedding_model_path=str(MODELS/'embedding_model.onnx'))
    results=[]
    for key in ['test/positive','test/negative']:
        for file in folders[key]:
            detector.reset(); clip=prepared[file][0]; scores=[]
            for offset in range(0,len(clip)-1279,1280): scores.append(float(next(iter(detector.predict(clip[offset:offset+1280]).values()))))
            results.append({'file':str(file),'positive':key.endswith('positive'),'duration_seconds':len(clip)/16000,'maximum_streaming_score':max(scores,default=0.)})
    report={'status':'EXPERIMENTAL','seed':24031,'warning':'No automatic app activation. Clip maxima are not false activations/hour. Test set must remain independent.','classifier_sha256':hashlib.sha256(args.output.read_bytes()).hexdigest(),'recordings':[{'file':str(f),'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'preprocessing':prepared[f][1]} for v in folders.values() for f in v],'evaluation':results,'thresholds':[{'threshold':t,'true_positive_clips':sum(r['positive'] and r['maximum_streaming_score']>=t for r in results),'positive_clips':sum(r['positive'] for r in results),'false_positive_clips':sum((not r['positive']) and r['maximum_streaming_score']>=t for r in results),'negative_clips':sum(not r['positive'] for r in results)} for t in [.5,.65,.8,.9,.95,.99]]}
    args.output.with_suffix('.report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('Created',args.output,'and report; model is NOT activated in the application.')

if __name__=='__main__': main()

